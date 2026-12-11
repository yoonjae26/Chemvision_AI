from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import (audit, create_tokens, decode_token, get_current_user, hash_password, join_code,
                               require_role, verify_password)
from app.models import (AIConversation, AIGeneratedLesson, AIMessage, ChemistryCalculationLog, Classroom,
                        Organization, OrganizationMember, User)

router = APIRouter(tags=["auth"])

Lang = Literal["ko", "vi", "en"]
Level = Literal["middle_school", "high_school", "university"]


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=1, max_length=80)
    role: Literal["student", "teacher", "institution_admin"] = "student"
    preferred_language: Lang = "en"
    educational_level: Level = "high_school"
    organization_name: str | None = Field(default=None, max_length=120)
    organization_code: str | None = Field(default=None, max_length=12)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class RefreshIn(BaseModel):
    refresh_token: str


class UserOut(BaseModel):
    id: str
    email: str
    display_name: str
    role: str
    preferred_language: str
    educational_level: str
    organization: dict | None = None


class UserPatch(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=80)
    preferred_language: Lang | None = None
    educational_level: Level | None = None


def _org_of(db: Session, user: User) -> Organization | None:
    m = db.query(OrganizationMember).filter_by(user_id=user.id).first()
    return db.get(Organization, m.organization_id) if m else None


def user_out(db: Session, user: User) -> dict:
    org = _org_of(db, user)
    return {**UserOut(id=user.id, email=user.email, display_name=user.display_name, role=user.role,
                      preferred_language=user.preferred_language, educational_level=user.educational_level).model_dump(),
            "organization": {"id": org.id, "name": org.name, "join_code": org.join_code if user.role != "student" else None,
                             "subscription_plan": org.subscription_plan} if org else None}


@router.post("/auth/register", status_code=201)
def register(body: RegisterIn, db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.query(User).filter(func.lower(User.email) == email).first():
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    org = None
    if body.organization_code:
        org = db.query(Organization).filter_by(join_code=body.organization_code.strip().upper()).first()
        if not org:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Organization code not found")
    user = User(email=email, password_hash=hash_password(body.password), display_name=body.display_name.strip(),
                role=body.role, preferred_language=body.preferred_language, educational_level=body.educational_level)
    db.add(user)
    db.flush()
    if body.role == "institution_admin" and not org:
        org = Organization(name=body.organization_name or f"{body.display_name}'s organization", join_code=join_code(8))
        db.add(org)
        db.flush()
    if org:
        db.add(OrganizationMember(organization_id=org.id, user_id=user.id, role=body.role))
    audit(db, "user.register", user, org.id if org else None, role=body.role)
    db.commit()
    return {"user": user_out(db, user), **create_tokens(user.id)}


@router.post("/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.query(User).filter(func.lower(User.email) == body.email.lower()).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    audit(db, "user.login", user)
    db.commit()
    return {"user": user_out(db, user), **create_tokens(user.id)}


@router.post("/auth/refresh")
def refresh(body: RefreshIn, db: Session = Depends(get_db)):
    uid = decode_token(body.refresh_token, "refresh")
    if not db.get(User, uid):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User no longer exists")
    return create_tokens(uid)


@router.get("/auth/me")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return user_out(db, user)


@router.patch("/users/me")
def patch_me(body: UserPatch, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(user, k, v)
    db.commit()
    return user_out(db, user)


# ---------------- institution administration ----------------

class OrgJoinIn(BaseModel):
    code: str = Field(min_length=4, max_length=12)


@router.post("/organizations/join")
def join_org(body: OrgJoinIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    org = db.query(Organization).filter_by(join_code=body.code.strip().upper()).first()
    if not org:
        raise HTTPException(404, "Organization code not found")
    if db.query(OrganizationMember).filter_by(user_id=user.id).first():
        raise HTTPException(409, "Already a member of an organization")
    db.add(OrganizationMember(organization_id=org.id, user_id=user.id, role=user.role))
    audit(db, "organization.join", user, org.id)
    db.commit()
    return user_out(db, user)


@router.get("/organizations/me/overview")
def org_overview(user: User = Depends(require_role("institution_admin")), db: Session = Depends(get_db)):
    org = _org_of(db, user)
    if not org:
        raise HTTPException(404, "No organization")
    rows = db.query(User, OrganizationMember).join(OrganizationMember, OrganizationMember.user_id == User.id) \
        .filter(OrganizationMember.organization_id == org.id).all()
    ids = [u.id for u, _ in rows]
    classrooms = db.query(Classroom).filter_by(organization_id=org.id).all()
    return {
        "organization": {"id": org.id, "name": org.name, "join_code": org.join_code, "plan": org.subscription_plan,
                         "type": org.organization_type},
        "counts": {
            "teachers": sum(1 for u, _ in rows if u.role == "teacher"),
            "students": sum(1 for u, _ in rows if u.role == "student"),
            "admins": sum(1 for u, _ in rows if u.role == "institution_admin"),
            "classrooms": len(classrooms),
        },
        "usage": {
            "ai_messages": db.query(AIMessage).join(AIConversation).filter(AIConversation.user_id.in_(ids)).count() if ids else 0,
            "calculations": db.query(ChemistryCalculationLog).filter(ChemistryCalculationLog.user_id.in_(ids)).count() if ids else 0,
            "lessons": db.query(AIGeneratedLesson).filter(AIGeneratedLesson.teacher_id.in_(ids)).count() if ids else 0,
        },
        "members": [{"id": u.id, "display_name": u.display_name, "email": u.email, "role": u.role,
                     "joined_at": m.joined_at.isoformat()} for u, m in rows],
        "classrooms": [{"id": c.id, "name": c.name, "educational_level": c.educational_level} for c in classrooms],
    }


@router.delete("/organizations/me/members/{user_id}", status_code=204)
def remove_member(user_id: str, user: User = Depends(require_role("institution_admin")), db: Session = Depends(get_db)):
    org = _org_of(db, user)
    if not org or user_id == user.id:
        raise HTTPException(400, "Cannot remove this member")
    m = db.query(OrganizationMember).filter_by(organization_id=org.id, user_id=user_id).first()
    if not m:
        raise HTTPException(404, "Member not found")
    db.delete(m)
    audit(db, "organization.remove_member", user, org.id, removed=user_id)
    db.commit()
