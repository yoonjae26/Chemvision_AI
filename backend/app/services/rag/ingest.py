"""Document ingestion (spec §7.3): validation → extraction (PyMuPDF for PDF) →
chemistry-aware chunking → optional BGE-M3 embeddings → database.
Every document must carry a licence and attribution; duplicates (same SHA-256)
are rejected."""
import hashlib
import json
import logging

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models import RAGChunk, RAGDocument
from app.repositories.datasets import knowledge, molecules, reactions
from app.services.rag import index
from app.services.rag.chunker import chunk_text

log = logging.getLogger("chemvision.rag")
MAX_BYTES = 25 * 1024 * 1024
LANGS = ("ko", "vi", "en")


class IngestError(ValueError):
    pass


def extract_pdf(data: bytes) -> list[tuple[int, str]]:
    import pymupdf
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as e:  # noqa: BLE001
        raise IngestError(f"not a readable PDF: {e}")
    pages = [(i + 1, p.get_text("text", sort=True)) for i, p in enumerate(doc)]
    doc.close()
    if not any(t.strip() for _, t in pages):
        raise IngestError("the PDF has no extractable text (scanned images need OCR first)")
    return pages


def ingest(db: Session, *, title: str, pages: list[tuple[int | None, str]], language: str, source_license: str,
           source_url: str | None = None, education_level: str | None = None, concept_id: str | None = None,
           uploaded_by: str | None = None, document_version: str = "1", reindex: bool = True) -> RAGDocument:
    if language not in LANGS:
        raise IngestError("language must be ko, vi or en")
    if not source_license or not source_license.strip():
        raise IngestError("a source licence is required for every document")
    body = "\n".join(t for _, t in pages)
    if len(body.strip()) < 40:
        raise IngestError("document has too little text")
    sha = hashlib.sha256((title + "\n" + body).encode("utf-8")).hexdigest()
    if db.scalar(select(RAGDocument).where(RAGDocument.sha256 == sha)):
        raise IngestError("this document is already indexed")
    doc = RAGDocument(title=title[:300], source_url=source_url, source_license=source_license[:120], language=language,
                      education_level=education_level, document_version=document_version, sha256=sha,
                      uploaded_by=uploaded_by, status="indexed")
    db.add(doc)
    db.flush()
    chunks = []
    for page, txt in pages:
        chunks += chunk_text(txt, page_number=page)
    vecs = index.embed([c.content for c in chunks]) if chunks else None
    parent_by_section: dict[str, str] = {}
    for i, c in enumerate(chunks):
        row = RAGChunk(document_id=doc.id, concept_id=concept_id, content=c.content, page_number=c.page_number,
                       section_title=c.section_title[:300], language=language, education_level=education_level,
                       source_url=source_url, source_license=source_license[:120], document_version=document_version,
                       embedding=vecs[i] if vecs else None, embedding_model="BAAI/bge-m3" if vecs else None)
        row.parent_chunk_id = parent_by_section.get(c.section_title)
        db.add(row)
        db.flush()
        parent_by_section.setdefault(c.section_title, row.id)
        if vecs and db.bind.dialect.name == "postgresql":
            db.execute(text("UPDATE rag_chunks SET embedding_vec = CAST(:v AS vector) WHERE id = :id"),
                       {"v": json.dumps(vecs[i]), "id": row.id})
    doc.chunk_count = len(chunks)
    if reindex:
        index.invalidate()
    return doc


KB_LICENSE = "ChemVision curated (refs. OpenStax Chemistry 2e, CC BY 4.0)"


def seed_from_datasets(db: Session) -> int:
    """Index the verified ChemVision datasets as RAG sources (idempotent)."""
    n = 0
    heads = {"summary": {"en": "Summary", "ko": "요약", "vi": "Tóm tắt"},
             "scientific_concept": {"en": "Scientific concept", "ko": "과학 개념", "vi": "Khái niệm khoa học"},
             "example": {"en": "Example", "ko": "예시", "vi": "Ví dụ"},
             "misconception": {"en": "Misconception", "ko": "오개념", "vi": "Hiểu lầm"},
             "formula": {"en": "Formula", "ko": "공식", "vi": "Công thức"}}

    def add(**kw):
        nonlocal n
        try:
            ingest(db, reindex=False, **kw)
            n += 1
        except IngestError:
            pass  # already indexed

    for tp in knowledge().topics:
        for lang in LANGS:
            c = tp["content"].get(lang)
            if not c:
                continue
            parts = []
            for key in ("summary", "scientific_concept", "formula", "example", "misconception"):
                if c.get(key):
                    parts.append(f"# {heads[key][lang]}\n{c[key]}")
            lv = c.get("levels") or {}
            for level, txt in lv.items():
                parts.append(f"# {level.replace('_', ' ').title()}\n{txt}")
            add(title=f"ChemVision KB — {c['title']}", pages=[(None, "\n\n".join(parts))], language=lang,
                source_license=KB_LICENSE, source_url="https://openstax.org/details/books/chemistry-2e",
                concept_id=tp["id"])
    for m in molecules().molecules:
        for lang in LANGS:
            add(title=f"{m['name'].get(lang, m['name']['en'])} ({m['formula']}) — PubChem CID {m['pubchem_cid']}",
                pages=[(None, f"{m['name'].get(lang)} {m['formula']}. {m['description'].get(lang, m['description']['en'])}"
                        f"\n{m.get('structure_note', '')}")],
                language=lang, source_license=m["source"].get("license", "PubChem (public domain)"), source_url=m["source"].get("url"),
                concept_id="molecular_geometry")
    for r in reactions().reactions:
        for lang in LANGS:
            add(title=f"{r['name'].get(lang, r['name']['en'])}: {r['equation']}",
                pages=[(None, f"{r['name'].get(lang)}\n{r['equation']}\n{r['explanation'].get(lang, r['explanation']['en'])}"
                        f"\n{r['conditions'].get(lang, r['conditions']['en'])}")],
                language=lang, source_license="ChemVision curated reaction library", concept_id="reaction_types")
    if n:
        index.invalidate()
    return n
