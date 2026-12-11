"""Teacher Assistant: AI lesson & quiz generation, editing, saving, export (PRD §3.8)."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import ai_rate_limit, audit, require_role
from app.models import AIGeneratedLesson, AIGeneratedQuiz, User
from app.schemas.ai import LessonContent, LessonRequest, LessonUpdate, QuizRequest, QuizUpdate
from app.services.ai.generators import generate_lesson, generate_quiz
from app.services.learning.export import lesson_html, quiz_html
from app.services.teacher import worksheet

router = APIRouter(prefix="/teacher", tags=["teacher"])
teacher_only = require_role("teacher", "institution_admin")


def _lesson_out(l: AIGeneratedLesson) -> dict:
    return {"id": l.id, "topic": l.topic, "educational_level": l.educational_level, "language": l.language,
            "status": l.status, "content": l.content_json, "model": l.model,
            "created_at": l.created_at.isoformat(), "updated_at": l.updated_at.isoformat() if l.updated_at else None}


def _own_lesson(db: Session, lid: str, user: User) -> AIGeneratedLesson:
    l = db.get(AIGeneratedLesson, lid)
    if not l or l.teacher_id != user.id:
        raise HTTPException(404, "Lesson not found")
    return l


@router.post("/lessons/generate", status_code=201, dependencies=[Depends(ai_rate_limit)])
def lessons_generate(body: LessonRequest, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    res = generate_lesson(body.topic, body.educational_level, body.language, body.duration_minutes,
                          body.learning_objectives)
    if res["content"] is None:
        raise HTTPException(422, {"code": "topic_not_supported",
                                  "message": "No verified content for this topic in offline mode. Choose a listed topic "
                                             "or configure an AI provider."})
    content = res["content"].model_dump()
    content["_meta"] = {"duration_minutes": body.duration_minutes, "mode": res["mode"], "topic_id": res["topic_id"]}
    l = AIGeneratedLesson(teacher_id=user.id, topic=body.topic, educational_level=body.educational_level,
                          language=body.language, content_json=content, status="draft", model=res["model"] or "offline-verified")
    db.add(l)
    audit(db, "lesson.generate", user, topic=body.topic, mode=res["mode"])
    db.commit()
    return {**_lesson_out(l), "mode": res["mode"]}


@router.get("/lessons")
def lessons(user: User = Depends(teacher_only), db: Session = Depends(get_db),
            limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
    q = db.query(AIGeneratedLesson).filter_by(teacher_id=user.id).order_by(AIGeneratedLesson.created_at.desc())
    return {"items": [_lesson_out(l) for l in q.offset(offset).limit(limit).all()], "total": q.count()}


@router.get("/lessons/{lid}")
def lesson(lid: str, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    return _lesson_out(_own_lesson(db, lid, user))


@router.patch("/lessons/{lid}")
def lesson_update(lid: str, body: LessonUpdate, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    l = _own_lesson(db, lid, user)
    if body.content is not None:
        meta = (l.content_json or {}).get("_meta", {})
        l.content_json = {**body.content.model_dump(), "_meta": {**meta, "edited": True}}
    if body.status:
        l.status = body.status
    db.commit()
    return _lesson_out(l)


@router.delete("/lessons/{lid}", status_code=204)
def lesson_delete(lid: str, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    db.delete(_own_lesson(db, lid, user))
    db.commit()


@router.post("/lessons/{lid}/export", response_class=HTMLResponse)
def lesson_export(lid: str, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    l = _own_lesson(db, lid, user)
    LessonContent.model_validate({k: v for k, v in l.content_json.items() if k != "_meta"})
    return HTMLResponse(lesson_html(l.content_json, l.language, l.educational_level))


# ---------------- quizzes ----------------

def _quiz_out(q: AIGeneratedQuiz) -> dict:
    return {"id": q.id, "topic": q.topic, "title": q.title, "language": q.language,
            "educational_level": q.educational_level, "questions": q.questions_json,
            "answer_key": q.answer_key_json, "model": q.model, "created_at": q.created_at.isoformat()}


def _own_quiz(db: Session, qid: str, user: User) -> AIGeneratedQuiz:
    q = db.get(AIGeneratedQuiz, qid)
    if not q or q.teacher_id != user.id:
        raise HTTPException(404, "Quiz not found")
    return q


@router.post("/quizzes/generate", status_code=201, dependencies=[Depends(ai_rate_limit)])
def quizzes_generate(body: QuizRequest, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    calc = min(body.calculation_count, body.question_count)
    res = generate_quiz(body.topic, body.educational_level, body.language, body.difficulty, body.question_count, calc)
    q = AIGeneratedQuiz(teacher_id=user.id, topic=res["topic"], title=body.title or res["title"], language=body.language,
                        educational_level=body.educational_level, questions_json=res["questions"],
                        answer_key_json=res["answer_key"], model=res["model"] or "offline-verified")
    db.add(q)
    audit(db, "quiz.generate", user, topic=body.topic, mode=res["mode"])
    db.commit()
    return {**_quiz_out(q), "mode": res["mode"]}


@router.get("/quizzes")
def quizzes(user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    items = db.query(AIGeneratedQuiz).filter_by(teacher_id=user.id).order_by(AIGeneratedQuiz.created_at.desc()).all()
    return {"items": [_quiz_out(q) for q in items], "total": len(items)}


@router.get("/quizzes/{qid}")
def quiz(qid: str, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    return _quiz_out(_own_quiz(db, qid, user))


@router.patch("/quizzes/{qid}")
def quiz_update(qid: str, body: QuizUpdate, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    q = _own_quiz(db, qid, user)
    if body.title is not None:
        q.title = body.title
    if body.questions is not None:
        qs = [x.model_dump() for x in body.questions]
        q.questions_json = qs
        q.answer_key_json = [{"index": i, "answer_index": x["answer_index"], "explanation": x["explanation"]}
                             for i, x in enumerate(qs)]
    db.commit()
    return _quiz_out(q)


@router.delete("/quizzes/{qid}", status_code=204)
def quiz_delete(qid: str, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    db.delete(_own_quiz(db, qid, user))
    db.commit()


@router.post("/quizzes/{qid}/export", response_class=HTMLResponse)
def quiz_export(qid: str, answers: bool = True, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    q = _own_quiz(db, qid, user)
    return HTMLResponse(quiz_html(q.title, q.questions_json, q.language, answers))


# ---------------- worksheets (printable; stateless: the client keeps / edits the JSON) ----------------

class WorksheetRequest(BaseModel):
    topic: str = Field(max_length=60)
    language: Literal["ko", "vi", "en"] = "en"
    educational_level: Literal["middle_school", "high_school", "university"] = "high_school"
    blanks: int = Field(default=5, ge=0, le=10)
    calculations: int = Field(default=4, ge=0, le=10)
    short_answers: int = Field(default=2, ge=0, le=3)
    seed: int | None = None


class WorksheetExport(BaseModel):
    worksheet: dict
    format: Literal["html", "pdf"] = "html"
    answers: bool = True


@router.post("/worksheets/generate", dependencies=[Depends(ai_rate_limit)])
def worksheet_generate(body: WorksheetRequest, user: User = Depends(teacher_only)):
    try:
        return worksheet.generate(body.topic, body.language, body.educational_level, body.blanks,
                                  body.calculations, body.short_answers, body.seed)
    except worksheet.WorksheetError as e:
        raise HTTPException(422, str(e))


@router.post("/worksheets/export")
def worksheet_export(body: WorksheetExport, user: User = Depends(teacher_only)):
    ws = body.worksheet
    required = {"title", "language", "fill_in", "word_bank", "calculations", "short_answers"}
    if not required <= set(ws) or ws.get("language") not in ("ko", "vi", "en"):
        raise HTTPException(422, f"worksheet must contain {sorted(required)}")
    try:
        html = worksheet.worksheet_html(ws, body.answers, pdf=body.format == "pdf")
    except (KeyError, TypeError) as e:
        raise HTTPException(422, f"malformed worksheet: {e}")
    if body.format == "html":
        return HTMLResponse(html)
    import tempfile
    from pathlib import Path

    from presentation_service.previews.preview import to_pdf
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp, "worksheet.html")
        src.write_text(html, encoding="utf-8")
        pdf = to_pdf(src)
    if not pdf or not pdf.startswith(b"%PDF"):
        raise HTTPException(503, "PDF export needs LibreOffice on the server; use format=html and print to PDF")
    name = f"chemvision_worksheet_{ws.get('topic', 'topic')}_{ws['language']}.pdf"
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}"'})
