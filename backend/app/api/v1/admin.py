"""Administration (spec §13): RAG documents, model registry, evaluations, feedback.
institution_admin only (RAG search for teachers is under /ai/rag/search)."""
import json
import logging
import os
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal, get_db
from app.core.security import audit, require_role
from app.models import AIFeedback, EvaluationRun, LLMModelVersion, RAGChunk, RAGDocument, User
from app.services.rag import index as rag_index
from app.services.rag.ingest import MAX_BYTES, IngestError, extract_pdf, ingest

log = logging.getLogger("chemvision.admin")
router = APIRouter(prefix="/admin", tags=["admin"])
admin_only = require_role("institution_admin")
ROOT = Path(__file__).resolve().parents[4]


# ---------------- RAG documents ----------------

def _doc(d: RAGDocument) -> dict:
    return {"id": d.id, "title": d.title, "language": d.language, "source_license": d.source_license,
            "source_url": d.source_url, "education_level": d.education_level, "document_version": d.document_version,
            "status": d.status, "chunk_count": d.chunk_count, "sha256": d.sha256, "created_at": d.created_at}


@router.get("/rag/documents")
def rag_documents(user: User = Depends(admin_only), db: Session = Depends(get_db)):
    docs = db.scalars(select(RAGDocument).order_by(RAGDocument.created_at.desc())).all()
    return {"documents": [_doc(d) for d in docs], "total_chunks": db.scalar(select(func.count(RAGChunk.id)))}


@router.post("/rag/documents", status_code=201)
async def rag_upload(file: UploadFile = File(...), title: str = Form(..., max_length=300),
                     language: str = Form(...), source_license: str = Form(..., max_length=120),
                     source_url: str | None = Form(None), education_level: str | None = Form(None),
                     concept_id: str | None = Form(None), document_version: str = Form("1"),
                     user: User = Depends(admin_only), db: Session = Depends(get_db)):
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "File larger than 25 MB")
    name = (file.filename or "").lower()
    try:
        if name.endswith(".pdf") or data[:5] == b"%PDF-":
            pages = extract_pdf(data)
        elif name.endswith((".txt", ".md")):
            try:
                pages = [(None, data.decode("utf-8"))]
            except UnicodeDecodeError:
                raise IngestError("text files must be UTF-8")
        else:
            raise IngestError("only PDF, TXT or MD files are accepted")
        doc = ingest(db, title=title, pages=pages, language=language, source_license=source_license,
                     source_url=source_url, education_level=education_level, concept_id=concept_id,
                     uploaded_by=user.id, document_version=document_version)
    except IngestError as e:
        db.rollback()
        raise HTTPException(422, str(e))
    audit(db, "rag.document.upload", user, document_id=doc.id, title=doc.title)
    db.commit()
    return _doc(doc)


@router.delete("/rag/documents/{doc_id}", status_code=204)
def rag_delete(doc_id: str, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    d = db.get(RAGDocument, doc_id)
    if not d:
        raise HTTPException(404, "Document not found")
    db.query(RAGChunk).filter_by(document_id=d.id).delete()
    db.delete(d)
    audit(db, "rag.document.delete", user, document_id=doc_id)
    db.commit()
    rag_index.invalidate()


# ---------------- model registry ----------------

class ModelIn(BaseModel):
    name: str = Field(min_length=3, max_length=120)
    base_model: str = Field(max_length=120)
    base_revision: str = Field(default="", max_length=80)
    adapter_path: str | None = Field(default=None, max_length=500)
    adapter_version: str | None = Field(default=None, max_length=40)
    dataset_version: str | None = Field(default=None, max_length=40)
    training_config: dict = Field(default_factory=dict)
    serving_url: str | None = Field(default=None, max_length=300)
    notes: str = Field(default="", max_length=4000)


class ModelPatch(BaseModel):
    status: str | None = Field(default=None, pattern="^(candidate|active|retired)$")
    serving_url: str | None = Field(default=None, max_length=300)
    notes: str | None = Field(default=None, max_length=4000)


def _model(m: LLMModelVersion) -> dict:
    return {"id": m.id, "name": m.name, "base_model": m.base_model, "base_revision": m.base_revision,
            "adapter_path": m.adapter_path, "adapter_version": m.adapter_version,
            "dataset_version": m.dataset_version, "training_config": m.training_config, "serving_url": m.serving_url,
            "status": m.status, "notes": m.notes, "created_at": m.created_at}


def apply_active_model(db: Session) -> LLMModelVersion | None:
    """Point the private provider at the active registry entry (served name = registry name)."""
    m = db.scalar(select(LLMModelVersion).where(LLMModelVersion.status == "active"))
    if m:
        os.environ["LOCAL_LLM_MODEL"] = m.name
        if m.serving_url:
            os.environ["LOCAL_LLM_BASE_URL"] = m.serving_url
        get_settings.cache_clear()
    return m


@router.get("/models")
def models(user: User = Depends(admin_only), db: Session = Depends(get_db)):
    rows = db.scalars(select(LLMModelVersion).order_by(LLMModelVersion.created_at.desc())).all()
    s = get_settings()
    return {"models": [_model(m) for m in rows],
            "serving": {"base_url_configured": bool(s.local_llm_base_url), "model": s.local_llm_model,
                        "external_llm_allowed": s.allow_external_llm}}


@router.post("/models", status_code=201)
def register_model(body: ModelIn, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    if db.scalar(select(LLMModelVersion).where(LLMModelVersion.name == body.name)):
        raise HTTPException(409, "A model with this name is already registered")
    m = LLMModelVersion(**body.model_dump(), status="candidate")
    db.add(m)
    audit(db, "model.register", user, name=body.name)
    db.commit()
    return _model(m)


@router.get("/models/{model_id}")
def get_model(model_id: str, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    m = db.get(LLMModelVersion, model_id)
    if not m:
        raise HTTPException(404, "Model not found")
    evals = db.scalars(select(EvaluationRun).where(EvaluationRun.model_version_id == m.id)
                       .order_by(EvaluationRun.created_at.desc())).all()
    return {**_model(m), "evaluations": [_eval(e, brief=True) for e in evals]}


@router.patch("/models/{model_id}")
def patch_model(model_id: str, body: ModelPatch, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    """status=active activates this version and retires the previous active one (rollback =
    activating an older version)."""
    m = db.get(LLMModelVersion, model_id)
    if not m:
        raise HTTPException(404, "Model not found")
    if body.serving_url is not None:
        m.serving_url = body.serving_url or None
    if body.notes is not None:
        m.notes = body.notes
    if body.status == "active" and m.status != "active":
        for other in db.scalars(select(LLMModelVersion).where(LLMModelVersion.status == "active")):
            other.status = "retired"
        m.status = "active"
        audit(db, "model.activate", user, name=m.name)
    elif body.status and body.status != "active":
        m.status = body.status
    db.commit()
    apply_active_model(db)
    return _model(m)


# ---------------- evaluations ----------------

ALLOWED_CONFIGS = {"engine_rag_offline", "base", "ft", "ft_rag", "ft_rag_engine"}
_eval_lock = threading.Lock()


class EvalRunIn(BaseModel):
    configs: list[str] = Field(default_factory=lambda: ["engine_rag_offline"], min_length=1, max_length=5)
    limit: int | None = Field(default=None, ge=15, le=1200)
    model_version_id: str | None = None
    base_model: str = Field(default="qwen3-base", max_length=120)


def _eval(e: EvaluationRun, brief: bool = False) -> dict:
    d = {"id": e.id, "model_version_id": e.model_version_id, "model_label": e.model_label,
         "benchmark_version": e.benchmark_version, "config": e.config, "status": e.status,
         "error_message": e.error_message, "created_at": e.created_at, "completed_at": e.completed_at}
    if e.metrics:
        d["summary"] = {k: {"status": v.get("status"), "targets": {t: x["met"] for t, x in v.get("targets", {}).items()},
                            "overall": v.get("overall")} for k, v in e.metrics.get("configs", {}).items()}
        if not brief:
            d["metrics"] = e.metrics
    return d


def _evaluate_module():
    p = str(ROOT / "ai" / "pipeline")
    if p not in sys.path:
        sys.path.insert(0, p)
    import evaluate  # noqa: PLC0415 — ai/pipeline/evaluate.py
    return evaluate


def _run_eval(run_id: str, body: dict):
    db = SessionLocal()
    try:
        e = db.get(EvaluationRun, run_id)
        e.status = "running"
        db.commit()
        ev = _evaluate_module()
        out_dir = ROOT / "ai" / "outputs" / "eval" / f"run-{run_id[:8]}"
        with _eval_lock:  # one evaluation at a time: the runner switches model settings
            rep = ev.run(body["configs"], body.get("limit"), body["base_model"], e.model_label, out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "report.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False, default=str),
                                             encoding="utf-8")
        e.metrics, e.results_path, e.status = rep, str(out_dir), "completed"
        e.benchmark_version = rep["benchmark_version"]
    except Exception as ex:  # noqa: BLE001
        log.exception("evaluation %s failed", run_id)
        e = db.get(EvaluationRun, run_id)
        e.status, e.error_message = "failed", str(ex)[:2000]
    finally:
        e.completed_at = datetime.now(timezone.utc)
        db.commit()
        db.close()


@router.post("/evaluations/run", status_code=202)
def run_evaluation(body: EvalRunIn, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    bad = set(body.configs) - ALLOWED_CONFIGS
    if bad:
        raise HTTPException(422, f"unknown configurations: {sorted(bad)}")
    if not (ROOT / "ai" / "outputs" / "benchmark" / "benchmark.jsonl").exists():
        raise HTTPException(409, "benchmark not built — run ai/pipeline/benchmark.py")
    label = get_settings().local_llm_model
    if body.model_version_id:
        m = db.get(LLMModelVersion, body.model_version_id)
        if not m:
            raise HTTPException(404, "Model not found")
        label = m.name
    e = EvaluationRun(model_version_id=body.model_version_id, model_label=label, benchmark_version="pending",
                      config=body.model_dump(), status="queued")
    db.add(e)
    audit(db, "evaluation.run", user, configs=body.configs)
    db.commit()
    if get_settings().presentation_jobs_inline:  # tests: run synchronously
        _run_eval(e.id, body.model_dump())
        db.refresh(e)
    else:
        threading.Thread(target=_run_eval, args=(e.id, body.model_dump()), daemon=True).start()
    return _eval(e)


@router.get("/evaluations")
def evaluations(user: User = Depends(admin_only), db: Session = Depends(get_db)):
    rows = db.scalars(select(EvaluationRun).order_by(EvaluationRun.created_at.desc()).limit(50)).all()
    return {"evaluations": [_eval(e, brief=True) for e in rows]}


@router.get("/evaluations/{run_id}")
def evaluation(run_id: str, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    e = db.get(EvaluationRun, run_id)
    if not e:
        raise HTTPException(404, "Evaluation not found")
    return _eval(e)


# ---------------- feedback ----------------

@router.get("/feedback")
def feedback_summary(user: User = Depends(admin_only), db: Session = Depends(get_db)):
    rows = db.execute(select(AIFeedback.category, AIFeedback.rating, func.count()).group_by(
        AIFeedback.category, AIFeedback.rating)).all()
    recent = db.scalars(select(AIFeedback).order_by(AIFeedback.created_at.desc()).limit(30)).all()
    return {"counts": [{"category": c, "rating": r, "n": n} for c, r, n in rows],
            "recent": [{"id": f.id, "message_id": f.message_id, "rating": f.rating, "category": f.category,
                        "comment": f.comment, "model_version": f.model_version, "created_at": f.created_at}
                       for f in recent]}
