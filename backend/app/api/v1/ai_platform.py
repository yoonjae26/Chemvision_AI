"""AI endpoints from spec §13: stream, explain, solve, feedback, tools, RAG search."""
import json
import time
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.ai import run_chat
from app.core.database import get_db
from app.core.security import ai_rate_limit, get_current_user
from app.models import AIConversation, AIFeedback, AIMessage, User
from app.schemas.ai import Language, Level, TutorRequest
from app.services.ai import solver, tools, tutor
from app.services.rag import index as rag_index

router = APIRouter(tags=["ai"])


def _sse(event: str, data) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post("/ai/stream", dependencies=[Depends(ai_rate_limit)])
def stream(body: TutorRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Server-sent events.  The answer is validated (engine check, citation check) *before*
    it is streamed, so an unverified number is never shown and then retracted:
    `meta` (sources, tool calls, retrieval) → `delta` chunks → `done`."""
    result, conv, msg = run_chat(body, user, db)

    def gen():
        yield _sse("meta", {"conversation_id": conv.id, "message_id": msg.id, "mode": result["mode"],
                            "intent": result["intent"], "sources": result["sources"],
                            "tool_calls": result["tool_calls"], "retrieval": result["retrieval"],
                            "calculation": result["calculation"]})
        text = result["answer"]
        for i in range(0, len(text), 48):
            yield _sse("delta", {"text": text[i:i + 48]})
        yield _sse("done", {"validation_issues": result["validation_issues"], "model": result["model"],
                            "latency_ms": result["latency_ms"]})
    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


class ExplainRequest(BaseModel):
    concept: str = Field(min_length=1, max_length=300)
    language: Language = "en"
    educational_level: Level = "high_school"


@router.post("/ai/explain", dependencies=[Depends(ai_rate_limit)])
def explain(body: ExplainRequest, user: User = Depends(get_current_user)):
    """One-shot concept explanation at the requested level (not stored as a conversation)."""
    prompt = {"en": f"Explain {body.concept}.", "ko": f"{body.concept}을 설명해 주세요.",
              "vi": f"Giải thích {body.concept}."}[body.language]
    r = tutor.answer(prompt if len(body.concept) < 60 else body.concept, body.language, body.educational_level)
    return {k: r[k] for k in ("answer", "structured", "sources", "related_topics", "simulation", "mode", "model",
                              "intent", "retrieval", "validation_issues")}


class SolveRequest(BaseModel):
    problem: str = Field(min_length=1, max_length=2000)
    language: Language = "en"
    educational_level: Level = "high_school"


@router.post("/ai/solve", dependencies=[Depends(ai_rate_limit)])
def solve(body: SolveRequest, user: User = Depends(get_current_user)):
    t0 = time.perf_counter()
    r = solver.solve(body.problem, body.language, body.educational_level)
    return {**r, "latency_ms": round((time.perf_counter() - t0) * 1000, 1)}


class ToolCall(BaseModel):
    tool: str = Field(max_length=60)
    arguments: dict = Field(default_factory=dict)


@router.get("/ai/tools")
def list_tools():
    return {"tools": tools.tool_specs(), "engine_version": tools.ENGINE_VERSION}


@router.post("/ai/tools/execute", dependencies=[Depends(ai_rate_limit)])
def execute_tool(body: ToolCall, user: User = Depends(get_current_user)):
    return tools.execute(body.model_dump())


class FeedbackIn(BaseModel):
    message_id: str = Field(max_length=36)
    rating: Literal[-1, 1]
    category: Literal["general", "wrong_fact", "wrong_calc", "unclear", "language", "unsafe", "other"] = "general"
    comment: str = Field(default="", max_length=2000)


@router.post("/ai/feedback", status_code=201)
def feedback(body: FeedbackIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    msg = db.get(AIMessage, body.message_id)
    if not msg or msg.role != "assistant":
        raise HTTPException(404, "Message not found")
    conv = db.get(AIConversation, msg.conversation_id)
    if not conv or conv.user_id != user.id:
        raise HTTPException(404, "Message not found")
    existing = db.query(AIFeedback).filter_by(user_id=user.id, message_id=msg.id).first()
    fb = existing or AIFeedback(user_id=user.id, message_id=msg.id)
    fb.rating, fb.category, fb.comment, fb.model_version = body.rating, body.category, body.comment, msg.model
    db.add(fb)
    db.commit()
    return {"id": fb.id, "message_id": msg.id, "rating": fb.rating, "category": fb.category, "updated": bool(existing)}


class RagQuery(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    language: Language | None = None
    k: int = Field(default=4, ge=1, le=10)


@router.post("/ai/rag/search")
def rag_search(body: RagQuery, user: User = Depends(get_current_user)):
    r = rag_index.search(body.query, body.language, body.k)
    for e in r["evidence"]:
        e["content"] = e["content"][:1200]
    return r
