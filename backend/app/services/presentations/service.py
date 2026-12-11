"""Presentation lifecycle: jobs, private storage, versions, slide-level editing.

Files live under  {storage_dir}/presentations/{teacher_id}/{presentation_id}/
    v{n}.pptx            immutable version files (originals are never overwritten)
    assets/*.png         RDKit molecule depictions
    previews/v{n}/*.png  LibreOffice previews of version n
A job is only marked completed after the saved file re-opens and passes the
PowerPoint validator (spec §18: validate before completion; never fake success).
"""
import logging
import random
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from presentation_service.previews.preview import render_previews
from presentation_service.renderers.pptx_renderer import render
from presentation_service.schema import Outline, OutlineItem
from presentation_service.schema import Presentation as Deck
from presentation_service.schema import Slide
from presentation_service.validators.pptx_validator import validate

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models import (Presentation, PresentationAsset, PresentationJob, PresentationSlide, PresentationVersion)
from app.schemas.presentation import PresentationConfig
from app.services.ai.providers import get_provider
from app.services.presentations.builder import DeckBuilder, plan_outline, validate_science

log = logging.getLogger("chemvision.presentations")
_pool: ThreadPoolExecutor | None = None
_pool_lock = threading.Lock()


def now():
    return datetime.now(timezone.utc)


def storage_root() -> Path:
    return Path(get_settings().storage_dir) / "presentations"


def pres_dir(p: Presentation) -> Path:
    return storage_root() / p.teacher_id / p.id


def model_label() -> str:
    p = get_provider()
    return f"{p.name}:{getattr(p, 'model', '')}" if p else "offline-verified-content"


def safe_filename(p: Presentation) -> str:
    topic = re.sub(r"[^a-z0-9]+", "_", (p.topic or "presentation").lower()).strip("_") or "presentation"
    return f"chemvision_{topic}_{p.language}_{p.created_at.year if p.created_at else now().year}.pptx"


# ------------------------------------------------------------------ jobs
def _executor() -> ThreadPoolExecutor:
    global _pool
    with _pool_lock:
        if _pool is None:
            _pool = ThreadPoolExecutor(max_workers=get_settings().max_presentation_jobs, thread_name_prefix="pptx")
        return _pool


def submit(job_id: str):
    if get_settings().presentation_jobs_inline:
        run_job(job_id)
    else:
        _executor().submit(run_job, job_id)


def new_job(db: Session, p: Presentation, job_type: str) -> PresentationJob:
    j = PresentationJob(teacher_id=p.teacher_id, presentation_id=p.id, job_type=job_type, status="queued")
    db.add(j)
    db.flush()
    return j


def _progress(db: Session, job: PresentationJob, pct: int, stage: str):
    job.progress, job.stage = pct, stage
    db.commit()


def run_job(job_id: str):
    db = SessionLocal()
    try:
        job = db.get(PresentationJob, job_id)
        p = db.get(Presentation, job.presentation_id)
        job.status, job.started_at = "running", now()
        if job.job_type in ("generate", "regenerate"):
            p.status = "running"
        db.commit()
        try:
            if job.job_type in ("generate", "regenerate"):
                _generate(db, p, job)
            note = {"generate": "generated", "regenerate": "regenerated"}.get(job.job_type, job.job_type)
            _render_version(db, p, job, note)
            job.status, job.progress, job.stage, job.completed_at = "completed", 100, "done", now()
            p.status = "completed"
            db.commit()
        except Exception as e:  # noqa: BLE001 — job failures are recorded, never raised into the pool
            log.exception("presentation job %s failed", job_id)
            db.rollback()
            job = db.get(PresentationJob, job_id)
            p = db.get(Presentation, job.presentation_id)
            job.status, job.error_message, job.completed_at = "failed", str(e)[:2000], now()
            p.status = "completed" if p.current_version else "failed"  # an older valid version stays downloadable
            db.commit()
    finally:
        db.close()


# ------------------------------------------------------------------ stages
def _generate(db: Session, p: Presentation, job: PresentationJob):
    cfg = PresentationConfig.model_validate(p.config_json)
    _progress(db, job, 5, "planning")
    outline = Outline.model_validate(p.outline_json) if p.outline_json else plan_outline(cfg)
    p.outline_json = outline.model_dump()
    _progress(db, job, 20, "retrieval")
    builder = DeckBuilder(cfg, outline, pres_dir(p) / "assets", seed=random.randrange(10 ** 6))
    _progress(db, job, 35, "content")
    deck, science = builder.build()
    _progress(db, job, 55, "validation")
    bad = [c for r in science for c in r["checks"] if not c["ok"]]
    if bad:
        raise ValueError(f"scientific validation failed: {bad[:3]}")
    _progress(db, job, 60, "assets")
    for s in db.scalars(select(PresentationSlide).where(PresentationSlide.presentation_id == p.id)):
        db.delete(s)
    for a in db.scalars(select(PresentationAsset).where(PresentationAsset.presentation_id == p.id)):
        db.delete(a)
    for rec in builder.asset_records:
        db.add(PresentationAsset(presentation_id=p.id, **rec))
    for s, item in zip(deck.slides, builder.slide_items):
        oi = item.model_dump()
        db.add(PresentationSlide(presentation_id=p.id, slide_number=s.slide_number, slide_type=s.type, title=s.title,
                                 content_json=s.model_dump(), speaker_notes=s.speaker_notes,
                                 asset_ids=[s.visual.asset_id] if s.visual.asset_id else [], outline_item_json=oi))
    p.title, p.slide_count, p.model_version = deck.title, len(deck.slides), model_label()
    db.flush()


def _assets_for(p: Presentation, slides: list[Slide], lang: str) -> dict:
    """Re-resolve assets from the datasets for the current slide set."""
    from app.repositories.datasets import elements, molecules
    from presentation_service.assets.molecules import molecule_png
    assets = {}
    for s in slides:
        aid = s.visual.asset_id
        if not aid or aid in assets:
            continue
        if s.visual.type == "atom_diagram" and aid in elements().by_symbol:
            el = elements().by_symbol[aid]
            name = el["name"].get(lang, el["name"]["en"]) if isinstance(el["name"], dict) else el["name"]
            assets[aid] = {"symbol": aid, "name": name, "shells": el["shells"]}
        elif s.visual.type == "molecule_2d" and aid in molecules().by_id:
            m = molecules().by_id[aid]
            path = pres_dir(p) / "assets" / f"{aid}.png"
            info = {"path": str(path)} if path.exists() else molecule_png(m["smiles"], m["formula"], path)
            assets[aid] = {"id": aid, "name": m["name"].get(lang, m["name"]["en"]), "formula": m["formula"], **info}
    return assets


def current_deck(db: Session, p: Presentation) -> Deck:
    rows = slides_of(db, p)
    cfg = p.config_json
    return Deck(title=p.title[:70], topic_id=p.topic, language=p.language, education_level=p.education_level,
                grade=cfg.get("grade"), duration_minutes=p.duration_minutes, theme=p.theme,
                slides=[{**r.content_json, "slide_number": i} for i, r in enumerate(rows, 1)])


def _render_version(db: Session, p: Presentation, job: PresentationJob, note: str):
    _progress(db, job, 70, "rendering")
    deck = current_deck(db, p)
    assets = _assets_for(p, deck.slides, p.language)
    n = (p.current_version or 0) + 1
    path = pres_dir(p) / f"v{n}.pptx"
    warnings = render(deck, assets, path)
    _progress(db, job, 85, "quality_assurance")
    report = validate(path, len(deck.slides), p.language)
    report["render_warnings"] = warnings
    report["science"] = [{"slide_number": s.slide_number, "checks": validate_science(s)} for s in deck.slides]
    if not report["ok"]:
        path.unlink(missing_ok=True)
        raise ValueError("PowerPoint validation failed: " + "; ".join(report["errors"][:5]))
    if get_settings().presentation_previews:
        _progress(db, job, 92, "previews")
        prev = render_previews(path, pres_dir(p) / "previews" / f"v{n}")
        report["previews"] = {"ok": prev["ok"], "reason": prev["reason"], "count": len(prev["images"]),
                              "renderer": prev.get("renderer")}
        if prev["ok"] and prev.get("pages") != len(deck.slides):
            raise ValueError(f"LibreOffice rendered {prev.get('pages')} pages for {len(deck.slides)} slides")
    size = path.stat().st_size
    db.add(PresentationVersion(presentation_id=p.id, version_number=n, file_path=str(path), file_size=size,
                               content_snapshot=deck.model_dump(), validation_json=report, note=note[:200]))
    p.current_version, p.file_path, p.file_size, p.validation_json = n, str(path), size, report
    p.slide_count = len(deck.slides)
    db.flush()


# ------------------------------------------------------------------ queries & edits
def slides_of(db: Session, p: Presentation) -> list[PresentationSlide]:
    return list(db.scalars(select(PresentationSlide).where(PresentationSlide.presentation_id == p.id)
                           .order_by(PresentationSlide.slide_number)))


def renumber(db: Session, p: Presentation, ordered: list[PresentationSlide]):
    for i, s in enumerate(ordered, 1):
        s.slide_number = i
        s.content_json = {**s.content_json, "slide_number": i}
    p.slide_count = len(ordered)


def update_slide(row: PresentationSlide, changes: dict) -> Slide:
    data = {**row.content_json, **{k: v for k, v in changes.items() if v is not None}}
    slide = Slide.model_validate(data)  # schema limits keep every template overflow-free
    bad = [c for c in validate_science(slide) if not c["ok"]]
    if bad:
        raise ValueError(f"scientific check failed: {bad[0]['value']} — {bad[0].get('detail') or 'invalid'}")
    row.content_json, row.title, row.speaker_notes = slide.model_dump(), slide.title, slide.speaker_notes
    row.slide_type = slide.type
    return slide


def regenerate_slide(db: Session, p: Presentation, row: PresentationSlide) -> Slide:
    cfg = PresentationConfig.model_validate(p.config_json)
    outline = Outline.model_validate(p.outline_json)
    item = OutlineItem.model_validate(row.outline_item_json) if row.outline_item_json else \
        OutlineItem(type=row.slide_type, title=row.title)
    b = DeckBuilder(cfg, outline, pres_dir(p) / "assets", seed=random.randrange(10 ** 6))
    if item.type == "quiz":
        b._quiz = None  # new questions from the bank / engine
    s = b.slide(item, row.slide_number)
    if s is None:
        raise ValueError("this slide cannot be regenerated from verified content")
    bad = [c for c in validate_science(s) if not c["ok"]]
    if bad:
        raise ValueError(f"scientific check failed: {bad[0]}")
    row.content_json, row.title, row.speaker_notes, row.slide_type = s.model_dump(), s.title, s.speaker_notes, s.type
    row.asset_ids = [s.visual.asset_id] if s.visual.asset_id else []
    return s
