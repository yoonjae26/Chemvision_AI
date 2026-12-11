"""AI Presentation Generator API (spec §10.9, §10.10, §13).  Teacher-only; every route
checks ownership, so a teacher can never read or download another teacher's files."""
import zipfile
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from presentation_service.schema import Outline
from presentation_service.templates.themes import THEMES

from app.core.database import get_db
from app.core.security import ai_rate_limit, audit, require_role
from app.models import Presentation, PresentationJob, PresentationSlide, PresentationVersion, User
from app.schemas.presentation import (GenerateRequest, PresentationConfig, PresentationPatch, RegenerateSlideRequest,
                                      ReorderRequest, SlideCreate, SlidePatch)
from app.services.ai.generators import available_topics
from app.services.presentations import service as svc
from app.services.presentations.builder import PresentationError, plan_outline

router = APIRouter(prefix="/teacher/presentations", tags=["presentations"])
teacher_only = require_role("teacher", "institution_admin")
PPTX_MIME = "application/vnd.openxmlformats-officedocument.presentationml.presentation"


def _own(db: Session, pid: str, user: User) -> Presentation:
    p = db.get(Presentation, pid)
    if not p or p.teacher_id != user.id:
        raise HTTPException(404, "Presentation not found")
    return p


def _busy(db: Session, p: Presentation) -> PresentationJob | None:
    return db.scalar(select(PresentationJob).where(PresentationJob.presentation_id == p.id,
                                                   PresentationJob.status.in_(("queued", "running"))))


def _not_busy(db: Session, p: Presentation):
    if _busy(db, p):
        raise HTTPException(409, "A generation job is still running for this presentation")


def _job_out(j: PresentationJob | None) -> dict | None:
    if not j:
        return None
    return {"id": j.id, "job_type": j.job_type, "status": j.status, "progress": j.progress, "stage": j.stage,
            "error_message": j.error_message, "created_at": j.created_at.isoformat(),
            "completed_at": j.completed_at.isoformat() if j.completed_at else None}


def _slide_out(s: PresentationSlide) -> dict:
    return {"id": s.id, "slide_number": s.slide_number, "slide_type": s.slide_type, "title": s.title,
            "content": s.content_json, "speaker_notes": s.speaker_notes, "asset_ids": s.asset_ids,
            "regenerable": bool(s.outline_item_json)}


def _out(db: Session, p: Presentation, full: bool = True) -> dict:
    last = db.scalar(select(PresentationJob).where(PresentationJob.presentation_id == p.id)
                     .order_by(PresentationJob.created_at.desc()))
    d = {"id": p.id, "title": p.title, "topic": p.topic, "language": p.language, "education_level": p.education_level,
         "duration_minutes": p.duration_minutes, "slide_count": p.slide_count, "theme": p.theme, "status": p.status,
         "current_version": p.current_version, "file_size": p.file_size, "model_version": p.model_version,
         "download_ready": p.status == "completed" and bool(p.current_version),
         "filename": svc.safe_filename(p), "created_at": p.created_at.isoformat(),
         "updated_at": p.updated_at.isoformat() if p.updated_at else None, "job": _job_out(last)}
    if full:
        d["config"] = p.config_json
        d["outline"] = p.outline_json
        d["slides"] = [_slide_out(s) for s in svc.slides_of(db, p)]
        v = p.validation_json or {}
        d["validation"] = {k: v.get(k) for k in ("ok", "errors", "warnings", "stats", "previews", "render_warnings")}
        d["versions"] = [{"version_number": x.version_number, "file_size": x.file_size, "note": x.note,
                          "created_at": x.created_at.isoformat(), "valid": (x.validation_json or {}).get("ok")}
                         for x in db.scalars(select(PresentationVersion).where(PresentationVersion.presentation_id == p.id)
                                             .order_by(PresentationVersion.version_number.desc()))]
    return d


def _queue(db: Session, p: Presentation, job_type: str) -> PresentationJob:
    j = svc.new_job(db, p, job_type)
    db.commit()
    svc.submit(j.id)
    db.refresh(j)
    return j


# ------------------------------------------------------------------ options & outline
@router.get("/options")
def options(language: str = "en", user: User = Depends(teacher_only)):
    return {"topics": available_topics(language),
            "themes": [{"id": t.name, "label": t.label, "background": t.background, "accent": t.accent,
                        "title": t.title, "text": t.text, "surface": t.surface} for t in THEMES.values()],
            "slide_types": ["title", "learning_objectives", "concept", "formula", "molecular_structure", "reaction",
                            "comparison", "diagram", "example", "exercise", "quiz", "summary", "references"]}


@router.post("/outline")
def outline(body: PresentationConfig, user: User = Depends(teacher_only)):
    """Stage 1 only: returns an editable outline. Nothing is stored or rendered."""
    try:
        return plan_outline(body).model_dump()
    except PresentationError as e:
        raise HTTPException(422, str(e))


# ------------------------------------------------------------------ generate / list / read
@router.post("/generate", status_code=status.HTTP_202_ACCEPTED, dependencies=[Depends(ai_rate_limit)])
def generate(body: GenerateRequest, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    cfg = PresentationConfig.model_validate(body.model_dump(exclude={"outline"}))
    try:
        ol: Outline = body.outline or plan_outline(cfg)
    except PresentationError as e:
        raise HTTPException(422, str(e))
    p = Presentation(teacher_id=user.id, title=ol.title, topic=ol.topic_id, language=cfg.language,
                     education_level=cfg.education_level, duration_minutes=cfg.duration_minutes,
                     slide_count=len(ol.items), theme=cfg.theme, status="queued", config_json=cfg.model_dump(),
                     outline_json=ol.model_dump())
    db.add(p)
    db.flush()
    audit(db, "presentation.generate", user, presentation_id=p.id, topic=ol.topic_id, language=cfg.language)
    _queue(db, p, "generate")
    db.refresh(p)
    return _out(db, p, full=False)


@router.get("")
def list_presentations(user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    rows = db.scalars(select(Presentation).where(Presentation.teacher_id == user.id)
                      .order_by(Presentation.created_at.desc()))
    return [_out(db, p, full=False) for p in rows]


@router.get("/{pid}")
def get_presentation(pid: str, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    return _out(db, _own(db, pid, user))


@router.get("/{pid}/jobs/{jid}")
def get_job(pid: str, jid: str, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    p = _own(db, pid, user)
    j = db.get(PresentationJob, jid)
    if not j or j.presentation_id != p.id:
        raise HTTPException(404, "Job not found")
    return _job_out(j)


@router.delete("/{pid}", status_code=204)
def delete_presentation(pid: str, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    p = _own(db, pid, user)
    _not_busy(db, p)
    import shutil
    shutil.rmtree(svc.pres_dir(p), ignore_errors=True)
    db.delete(p)
    audit(db, "presentation.delete", user, presentation_id=pid)
    db.commit()


# ------------------------------------------------------------------ editing (each edit renders a new version)
@router.patch("/{pid}")
def patch_presentation(pid: str, body: PresentationPatch, user: User = Depends(teacher_only),
                       db: Session = Depends(get_db)):
    p = _own(db, pid, user)
    _not_busy(db, p)
    if body.title:
        p.title = body.title
    if body.theme:
        p.theme = body.theme
        p.config_json = {**p.config_json, "theme": body.theme}
    _queue(db, p, "render")
    return _out(db, p)


@router.patch("/{pid}/slides/{sid}")
def patch_slide(pid: str, sid: str, body: SlidePatch, user: User = Depends(teacher_only),
                db: Session = Depends(get_db)):
    p = _own(db, pid, user)
    _not_busy(db, p)
    row = db.get(PresentationSlide, sid)
    if not row or row.presentation_id != p.id:
        raise HTTPException(404, "Slide not found")
    try:
        svc.update_slide(row, body.model_dump(exclude_unset=True))
    except ValueError as e:
        raise HTTPException(422, str(e))
    _queue(db, p, "render")
    return _out(db, p)


@router.post("/{pid}/slides", status_code=201)
def add_slide(pid: str, body: SlideCreate, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    p = _own(db, pid, user)
    _not_busy(db, p)
    rows = svc.slides_of(db, p)
    if len(rows) >= 40:
        raise HTTPException(422, "A presentation can have at most 40 slides")
    new = PresentationSlide(presentation_id=p.id, slide_number=0, slide_type=body.slide.type, title=body.slide.title,
                            content_json={}, speaker_notes="", asset_ids=[])
    try:
        svc.update_slide(new, body.slide.model_dump())
    except ValueError as e:
        raise HTTPException(422, str(e))
    db.add(new)
    rows.insert(min(body.position, len(rows) + 1) - 1, new)
    svc.renumber(db, p, rows)
    _queue(db, p, "render")
    return _out(db, p)


@router.delete("/{pid}/slides/{sid}")
def delete_slide(pid: str, sid: str, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    p = _own(db, pid, user)
    _not_busy(db, p)
    rows = svc.slides_of(db, p)
    row = next((r for r in rows if r.id == sid), None)
    if not row:
        raise HTTPException(404, "Slide not found")
    if len(rows) == 1:
        raise HTTPException(422, "A presentation needs at least one slide")
    rows.remove(row)
    db.delete(row)
    svc.renumber(db, p, rows)
    _queue(db, p, "render")
    return _out(db, p)


@router.put("/{pid}/slides/order")
def reorder(pid: str, body: ReorderRequest, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    p = _own(db, pid, user)
    _not_busy(db, p)
    rows = {r.id: r for r in svc.slides_of(db, p)}
    if sorted(body.slide_ids) != sorted(rows):
        raise HTTPException(422, "slide_ids must list every slide exactly once")
    svc.renumber(db, p, [rows[i] for i in body.slide_ids])
    _queue(db, p, "render")
    return _out(db, p)


@router.post("/{pid}/regenerate-slide", dependencies=[Depends(ai_rate_limit)])
def regenerate_slide(pid: str, body: RegenerateSlideRequest, user: User = Depends(teacher_only),
                     db: Session = Depends(get_db)):
    p = _own(db, pid, user)
    _not_busy(db, p)
    row = db.get(PresentationSlide, body.slide_id)
    if not row or row.presentation_id != p.id:
        raise HTTPException(404, "Slide not found")
    try:
        svc.regenerate_slide(db, p, row)
    except ValueError as e:
        raise HTTPException(422, str(e))
    _queue(db, p, "regenerate_slide")
    return _out(db, p)


@router.post("/{pid}/regenerate", dependencies=[Depends(ai_rate_limit)])
def regenerate(pid: str, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    p = _own(db, pid, user)
    _not_busy(db, p)
    _queue(db, p, "regenerate")
    return _out(db, p)


# ------------------------------------------------------------------ files
def _version(db: Session, p: Presentation, version: int | None) -> PresentationVersion:
    n = version or p.current_version
    v = db.scalar(select(PresentationVersion).where(PresentationVersion.presentation_id == p.id,
                                                    PresentationVersion.version_number == n))
    if not v:
        raise HTTPException(404, "Version not found")
    return v


@router.get("/{pid}/download")
def download(pid: str, version: int | None = Query(None, ge=1), user: User = Depends(teacher_only),
             db: Session = Depends(get_db)):
    p = _own(db, pid, user)                                # authenticated teacher who owns it
    if not p.current_version:
        raise HTTPException(409, "The presentation has not finished generating")
    v = _version(db, p, version)
    path = Path(v.file_path)
    root = svc.storage_root().resolve()
    if root not in path.resolve().parents or not path.exists():  # file must exist inside private storage
        raise HTTPException(410, "The generated file is missing; regenerate the presentation")
    try:
        with zipfile.ZipFile(path) as z:                   # must be a valid PPTX package
            if "ppt/presentation.xml" not in z.namelist() or z.testzip():
                raise zipfile.BadZipFile
    except zipfile.BadZipFile:
        raise HTTPException(500, "The stored file is not a valid PPTX")
    if not (v.validation_json or {}).get("ok"):
        raise HTTPException(409, "This version did not pass validation")
    audit(db, "presentation.download", user, presentation_id=p.id, version=v.version_number)
    db.commit()
    name = svc.safe_filename(p)
    if version and version != p.current_version:
        name = name.replace(".pptx", f"_v{version}.pptx")
    return FileResponse(path, media_type=PPTX_MIME, filename=name)


@router.get("/{pid}/previews/{n}")
def preview(pid: str, n: int, version: int | None = Query(None, ge=1), user: User = Depends(teacher_only),
            db: Session = Depends(get_db)):
    p = _own(db, pid, user)
    v = _version(db, p, version)
    img = svc.pres_dir(p) / "previews" / f"v{v.version_number}" / f"slide_{n:02d}.png"
    if not img.exists():
        raise HTTPException(404, "Preview not available")
    return FileResponse(img, media_type="image/png", headers={"Cache-Control": "private, max-age=3600"})
