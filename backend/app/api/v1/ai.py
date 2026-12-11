"""AI Tutor + student practice/progress endpoints."""
import random

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import ai_rate_limit, get_current_user
from app.models import AIConversation, AIMessage, LearningProgress, User
from app.repositories.datasets import knowledge
from app.schemas.ai import Language, Level, TutorRequest
from app.services.ai import tutor
from app.services.ai.generators import _bank_mcq, available_topics, calculation_question
from app.services.ai.providers import get_provider
from app.services.learning.service import grade, recommendations, update_progress

router = APIRouter()


@router.get("/ai/status", tags=["ai"])
def ai_status():
    p = get_provider()
    s = get_settings()
    return {"mode": "llm" if p else "offline", "provider": p.name if p else None,
            "model": getattr(p, "model", None) if p else None,
            "private_inference": (p is None or p.name == "local"), "external_llm_allowed": s.allow_external_llm,
            "rate_limit_per_minute": s.ai_rate_limit_per_minute}


@router.post("/ai/tutor/chat", tags=["ai"], dependencies=[Depends(ai_rate_limit)])
@router.post("/ai/chat", tags=["ai"], dependencies=[Depends(ai_rate_limit)])
def tutor_chat(body: TutorRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    result, conv, msg = run_chat(body, user, db)
    return {**result, "conversation_id": conv.id, "message_id": msg.id}


def run_chat(body: TutorRequest, user: User, db: Session):
    """Answer one tutor turn and persist it (shared by /ai/chat and /ai/stream)."""
    conv = None
    if body.conversation_id:
        conv = db.get(AIConversation, body.conversation_id)
        if not conv or conv.user_id != user.id:
            raise HTTPException(404, "Conversation not found")
    if not conv:
        conv = AIConversation(user_id=user.id, conversation_type="tutor", language=body.language,
                              educational_level=body.educational_level)
        db.add(conv)
        db.flush()
    history = [{"role": m.role, "content": m.content} for m in
               db.query(AIMessage).filter_by(conversation_id=conv.id).order_by(AIMessage.created_at).all()]
    result = tutor.answer(body.message, body.language, body.educational_level, history, context=body.context)
    db.add(AIMessage(conversation_id=conv.id, role="user", content=body.message))
    msg = AIMessage(conversation_id=conv.id, role="assistant", content=result["answer"], payload_json=result,
                    model=result["model"] or "offline-verified", token_usage=result["token_usage"],
                    latency_ms=result["latency_ms"])
    db.add(msg)
    db.commit()
    return result, conv, msg


@router.get("/ai/conversations", tags=["ai"])
def conversations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    convs = db.query(AIConversation).filter_by(user_id=user.id).order_by(AIConversation.created_at.desc()).limit(30).all()
    out = []
    for c in convs:
        first = db.query(AIMessage).filter_by(conversation_id=c.id, role="user").order_by(AIMessage.created_at).first()
        out.append({"id": c.id, "language": c.language, "educational_level": c.educational_level,
                    "created_at": c.created_at.isoformat(), "title": (first.content[:60] if first else "")})
    return {"items": out}


@router.get("/ai/conversations/{cid}", tags=["ai"])
def conversation(cid: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = db.get(AIConversation, cid)
    if not c or c.user_id != user.id:
        raise HTTPException(404, "Conversation not found")
    msgs = db.query(AIMessage).filter_by(conversation_id=cid).order_by(AIMessage.created_at).all()
    return {"id": c.id, "messages": [{"role": m.role, "content": m.content, "payload": m.payload_json} for m in msgs]}


# ---------------- practice (students) ----------------

class PracticeOut(BaseModel):
    topic: str | None = None
    language: Language = "en"
    educational_level: Level = "high_school"
    count: int = Field(default=5, ge=1, le=15)
    include_calculations: bool = True


@router.get("/topics", tags=["learning"])
def topics(language: Language = "en"):
    return {"items": available_topics(language)}


@router.post("/practice/generate", tags=["learning"])
def practice_generate(body: PracticeOut, user: User = Depends(get_current_user)):
    rng = random.Random()
    bank = knowledge().questions_for(body.topic, body.educational_level)
    bank = bank[:]
    rng.shuffle(bank)
    n_calc = min(2, body.count // 2) if body.include_calculations and body.topic in (None, "", "mole_concept", "molar_mass", "stoichiometry") else 0
    qs = [_bank_mcq(q, body.language).model_dump() for q in bank[:body.count - n_calc]]
    qs += [calculation_question(body.language, rng).model_dump() for _ in range(n_calc)]
    # practice is self-check: answers are returned so the client can show instant feedback,
    # but the server re-grades on submit for progress tracking.
    return {"questions": qs}


class PracticeSubmit(BaseModel):
    questions: list[dict] = Field(min_length=1, max_length=30)
    answers: list[int | None]


@router.post("/practice/submit", tags=["learning"])
def practice_submit(body: PracticeSubmit, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    for q in body.questions:
        if not isinstance(q.get("answer_index"), int) or not isinstance(q.get("options"), list):
            raise HTTPException(422, "Malformed question")
    score, feedback = grade(body.questions, body.answers)
    if user.role == "student":
        update_progress(db, user.id, feedback)
        db.commit()
    return {"score": score, "feedback": feedback}


@router.get("/progress/me", tags=["learning"])
def my_progress(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(LearningProgress).filter_by(student_id=user.id).all()
    return {"items": [{"topic": p.topic, "mastery_score": p.mastery_score, "attempts": p.attempts, "correct": p.correct,
                       "misconceptions": p.misconceptions_json, "last_activity_at": p.last_activity_at.isoformat()}
                      for p in rows],
            "recommendations": recommendations(rows)}
