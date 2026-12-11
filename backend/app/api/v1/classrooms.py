"""Classrooms, members, assignments, submissions and analytics (PRD §3.9, §11.7).
Access rules: a classroom is visible to its teacher, its students, and the
institution admin of the same organization (data isolated by organization)."""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import audit, get_current_user, join_code, require_role
from app.models import (AIGeneratedQuiz, Assignment, AssignmentSubmission, Classroom, ClassroomMember,
                        OrganizationMember, User)
from app.schemas.ai import Level
from app.services.learning.export import report_html
from app.services.learning.service import classroom_analytics, grade, public_questions, update_progress

router = APIRouter(prefix="/classrooms", tags=["classrooms"])


class ClassroomIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    educational_level: Level = "high_school"
    subject: str = Field(default="chemistry", max_length=60)


class MemberIn(BaseModel):
    email: EmailStr


class JoinIn(BaseModel):
    code: str = Field(min_length=4, max_length=12)


class AssignmentIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=2000)
    due_date: datetime | None = None
    quiz_id: str


class SubmissionIn(BaseModel):
    answers: list[int | None] = Field(max_length=50)


def _org_id(db: Session, user: User) -> str | None:
    m = db.query(OrganizationMember).filter_by(user_id=user.id).first()
    return m.organization_id if m else None


def _access(db: Session, cid: str, user: User, manage: bool = False) -> Classroom:
    c = db.get(Classroom, cid)
    if not c:
        raise HTTPException(404, "Classroom not found")
    if c.teacher_id == user.id:
        return c
    if user.role == "institution_admin" and c.organization_id and c.organization_id == _org_id(db, user):
        return c
    if not manage and db.query(ClassroomMember).filter_by(classroom_id=cid, student_id=user.id).first():
        return c
    raise HTTPException(404, "Classroom not found")  # don't leak existence


def _out(db: Session, c: Classroom, user: User) -> dict:
    teacher = db.get(User, c.teacher_id)
    return {"id": c.id, "name": c.name, "educational_level": c.educational_level, "subject": c.subject,
            "join_code": c.join_code if user.role != "student" else None,
            "teacher": teacher.display_name if teacher else None,
            "student_count": db.query(ClassroomMember).filter_by(classroom_id=c.id).count(),
            "created_at": c.created_at.isoformat()}


@router.post("", status_code=201)
def create(body: ClassroomIn, user: User = Depends(require_role("teacher", "institution_admin")),
           db: Session = Depends(get_db)):
    c = Classroom(name=body.name, educational_level=body.educational_level, subject=body.subject,
                  teacher_id=user.id, organization_id=_org_id(db, user), join_code=join_code())
    db.add(c)
    audit(db, "classroom.create", user, c.organization_id, name=body.name)
    db.commit()
    return _out(db, c, user)


@router.get("")
def list_classrooms(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role == "student":
        cs = db.query(Classroom).join(ClassroomMember).filter(ClassroomMember.student_id == user.id).all()
    elif user.role == "institution_admin" and _org_id(db, user):
        org = _org_id(db, user)
        cs = db.query(Classroom).filter((Classroom.organization_id == org) | (Classroom.teacher_id == user.id)).all()
    else:
        cs = db.query(Classroom).filter_by(teacher_id=user.id).all()
    return {"items": [_out(db, c, user) for c in cs], "total": len(cs)}


@router.post("/join")
def join(body: JoinIn, user: User = Depends(require_role("student")), db: Session = Depends(get_db)):
    c = db.query(Classroom).filter_by(join_code=body.code.strip().upper()).first()
    if not c:
        raise HTTPException(404, "Invalid classroom code")
    if not db.query(ClassroomMember).filter_by(classroom_id=c.id, student_id=user.id).first():
        db.add(ClassroomMember(classroom_id=c.id, student_id=user.id))
        db.commit()
    return _out(db, c, user)


@router.get("/{cid}")
def get(cid: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = _access(db, cid, user)
    out = _out(db, c, user)
    if user.role != "student":
        out["students"] = [{"id": u.id, "display_name": u.display_name, "email": u.email}
                           for u in db.query(User).join(ClassroomMember, ClassroomMember.student_id == User.id)
                           .filter(ClassroomMember.classroom_id == cid).all()]
    out["assignments"] = [_assignment_out(db, a, user) for a in
                          db.query(Assignment).filter_by(classroom_id=cid).order_by(Assignment.created_at.desc()).all()]
    return out


@router.post("/{cid}/members", status_code=201)
def add_member(cid: str, body: MemberIn, user: User = Depends(require_role("teacher", "institution_admin")),
               db: Session = Depends(get_db)):
    c = _access(db, cid, user, manage=True)
    student = db.query(User).filter(func.lower(User.email) == body.email.lower()).first()
    if not student or student.role != "student":
        raise HTTPException(404, "No student account with this email. Share the join code instead.")
    if not db.query(ClassroomMember).filter_by(classroom_id=c.id, student_id=student.id).first():
        db.add(ClassroomMember(classroom_id=c.id, student_id=student.id))
        db.commit()
    return {"id": student.id, "display_name": student.display_name, "email": student.email}


@router.delete("/{cid}/members/{sid}", status_code=204)
def remove_member(cid: str, sid: str, user: User = Depends(require_role("teacher", "institution_admin")),
                  db: Session = Depends(get_db)):
    _access(db, cid, user, manage=True)
    m = db.query(ClassroomMember).filter_by(classroom_id=cid, student_id=sid).first()
    if m:
        db.delete(m)
        db.commit()


# ---------------- assignments ----------------

def _assignment_out(db: Session, a: Assignment, user: User) -> dict:
    out = {"id": a.id, "title": a.title, "description": a.description,
           "due_date": a.due_date.isoformat() if a.due_date else None, "question_count": len(a.questions_json or []),
           "created_at": a.created_at.isoformat()}
    if user.role == "student":
        sub = db.query(AssignmentSubmission).filter_by(assignment_id=a.id, student_id=user.id).first()
        out["submission"] = {"score": sub.score, "submitted_at": sub.submitted_at.isoformat()} if sub else None
    else:
        out["submissions"] = db.query(AssignmentSubmission).filter_by(assignment_id=a.id).count()
    return out


@router.post("/{cid}/assignments", status_code=201)
def create_assignment(cid: str, body: AssignmentIn, user: User = Depends(require_role("teacher", "institution_admin")),
                      db: Session = Depends(get_db)):
    c = _access(db, cid, user, manage=True)
    quiz = db.get(AIGeneratedQuiz, body.quiz_id)
    if not quiz or quiz.teacher_id != user.id:
        raise HTTPException(404, "Quiz not found")
    a = Assignment(classroom_id=c.id, teacher_id=user.id, title=body.title, description=body.description,
                   due_date=body.due_date, quiz_id=quiz.id, questions_json=quiz.questions_json)
    db.add(a)
    audit(db, "assignment.create", user, c.organization_id, classroom=c.id)
    db.commit()
    return _assignment_out(db, a, user)


@router.get("/{cid}/assignments/{aid}")
def get_assignment(cid: str, aid: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _access(db, cid, user)
    a = db.get(Assignment, aid)
    if not a or a.classroom_id != cid:
        raise HTTPException(404, "Assignment not found")
    out = _assignment_out(db, a, user)
    if user.role == "student":
        sub = db.query(AssignmentSubmission).filter_by(assignment_id=aid, student_id=user.id).first()
        out["questions"] = a.questions_json if sub else public_questions(a.questions_json)
        out["feedback"] = sub.feedback_json if sub else None
        out["answers"] = sub.answers_json if sub else None
    else:
        out["questions"] = a.questions_json
        out["results"] = [{"student": db.get(User, s.student_id).display_name, "score": s.score,
                           "submitted_at": s.submitted_at.isoformat()}
                          for s in db.query(AssignmentSubmission).filter_by(assignment_id=aid).all()]
    return out


@router.post("/{cid}/assignments/{aid}/submit")
def submit(cid: str, aid: str, body: SubmissionIn, user: User = Depends(require_role("student")),
           db: Session = Depends(get_db)):
    _access(db, cid, user)
    a = db.get(Assignment, aid)
    if not a or a.classroom_id != cid:
        raise HTTPException(404, "Assignment not found")
    if db.query(AssignmentSubmission).filter_by(assignment_id=aid, student_id=user.id).first():
        raise HTTPException(409, "Already submitted")
    score, feedback = grade(a.questions_json, body.answers)
    db.add(AssignmentSubmission(assignment_id=aid, student_id=user.id, answers_json=body.answers, score=score,
                                feedback_json=feedback))
    update_progress(db, user.id, feedback)
    db.commit()
    return {"score": score, "feedback": feedback}


# ---------------- analytics ----------------

@router.get("/{cid}/analytics")
def analytics(cid: str, user: User = Depends(require_role("teacher", "institution_admin")), db: Session = Depends(get_db)):
    _access(db, cid, user, manage=True)
    return classroom_analytics(db, cid)


@router.get("/{cid}/report", response_class=HTMLResponse)
def report(cid: str, lang: str = "en", user: User = Depends(require_role("teacher", "institution_admin")),
           db: Session = Depends(get_db)):
    c = _access(db, cid, user, manage=True)
    return HTMLResponse(report_html(c.name, classroom_analytics(db, cid), lang))
