import logging
import time

from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1 import admin, ai, ai_platform, auth, chemistry, classrooms, library, presentations, teacher
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.prompts.registry import seed_prompt_versions
from app.repositories import datasets
from app.services.chemistry.errors import ChemistryError

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("chemvision")
settings = get_settings()

app = FastAPI(title="ChemVision AI API", version="1.0.0",
              description="See Chemistry. Understand Chemistry. Teach Chemistry.")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_list, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])


@app.exception_handler(ChemistryError)
async def chemistry_error(_: Request, exc: ChemistryError):
    return JSONResponse(status_code=422, content={"error": exc.to_dict()})


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError):
    errs = [{"field": ".".join(str(x) for x in e["loc"][1:]), "message": e["msg"]} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"error": {"code": "validation_error", "message": "Invalid input",
                                                            "details": {"fields": errs}}})


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    # Log full details server-side, return nothing sensitive to the client.
    log.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"error": {"code": "internal_error", "message": "Internal server error"}})


@app.middleware("http")
async def timing(request: Request, call_next):
    t0 = time.perf_counter()
    response = await call_next(request)
    ms = (time.perf_counter() - t0) * 1000
    response.headers["X-Response-Time-ms"] = f"{ms:.1f}"
    if response.status_code >= 400:
        log.warning("%s %s -> %s (%.0f ms)", request.method, request.url.path, response.status_code, ms)
    return response


api = APIRouter(prefix="/api/v1")
for r in (auth.router, library.router, chemistry.router, ai.router, ai_platform.router, admin.router,
          presentations.router, teacher.router,
          classrooms.router):
    api.include_router(r)
app.include_router(api)


@app.get("/api/health")
def health():
    return {"status": "ok", "elements": len(datasets.elements().elements),
            "molecules": len(datasets.molecules().molecules), "reactions": len(datasets.reactions().reactions)}


@app.on_event("startup")
def startup():
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_prompt_versions(db)
        try:  # index the verified datasets as RAG sources (idempotent, ~1 s)
            from app.services.rag.ingest import seed_from_datasets
            n = seed_from_datasets(db)
            db.commit()
            if n:
                log.info("RAG: indexed %d verified dataset documents", n)
        except Exception:  # noqa: BLE001 — retrieval falls back to the knowledge base
            db.rollback()
            log.exception("RAG seeding failed")
        try:  # serve the registry's active model version, if one is activated
            m = admin.apply_active_model(db)
            if m:
                log.info("model registry: active model %s", m.name)
        except Exception:  # noqa: BLE001
            log.exception("model registry lookup failed")
    # warm dataset caches so the first request is fast
    datasets.elements(), datasets.molecules(), datasets.reactions(), datasets.knowledge()
    log.info("ChemVision API ready (AI provider setting: %s)", settings.ai_provider)
