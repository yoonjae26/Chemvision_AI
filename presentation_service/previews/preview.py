"""Slide preview images (spec §10.2 'Slide Preview Generation').

Renders the real .pptx through LibreOffice Impress (headless) to PDF, then rasterises
each page with PyMuPDF.  This doubles as the 'opens in LibreOffice Impress' check.
If LibreOffice is not installed, previews are skipped (the frontend falls back to
its HTML preview of the slide JSON) and the caller is told so."""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

CANDIDATES = [
    os.environ.get("SOFFICE_PATH", ""),
    r"C:\Program Files\LibreOffice\program\soffice.exe",
    r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
    "/usr/bin/soffice", "/usr/bin/libreoffice", "/Applications/LibreOffice.app/Contents/MacOS/soffice",
]


def soffice() -> str | None:
    for c in CANDIDATES:
        if c and Path(c).exists():
            return c
    return shutil.which("soffice") or shutil.which("libreoffice")


def render_previews(pptx: Path, out_dir: Path, dpi: int = 60, timeout: int = 120) -> dict:
    exe = soffice()
    if not exe:
        return {"ok": False, "reason": "LibreOffice not installed", "images": []}
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        # A private profile dir lets several conversions run without clashing.
        profile = Path(tmp, "profile").as_uri()
        cmd = [exe, f"-env:UserInstallation={profile}", "--headless", "--norestore", "--convert-to", "pdf",
               "--outdir", tmp, str(pptx)]
        try:
            subprocess.run(cmd, capture_output=True, timeout=timeout, check=False)
        except subprocess.TimeoutExpired:
            return {"ok": False, "reason": "LibreOffice timed out", "images": []}
        pdf = Path(tmp, pptx.with_suffix(".pdf").name)
        if not pdf.exists():
            return {"ok": False, "reason": "LibreOffice could not open the presentation", "images": []}
        import pymupdf
        doc = pymupdf.open(pdf)
        images = []
        for old in out_dir.glob("slide_*.png"):
            old.unlink()
        for i, page in enumerate(doc, 1):
            p = out_dir / f"slide_{i:02d}.png"
            page.get_pixmap(dpi=dpi).save(p)
            images.append(str(p))
        pages = len(doc)
        doc.close()
    return {"ok": True, "reason": None, "images": images, "pages": pages, "renderer": "LibreOffice Impress"}


def to_pdf(src: Path, timeout: int = 120) -> bytes | None:
    """Convert a document (HTML, DOCX, PPTX) to PDF with LibreOffice; None if unavailable or failed.
    HTML goes through Writer/Web so the page's own print CSS and system CJK fonts are used."""
    exe = soffice()
    if not exe:
        return None
    with tempfile.TemporaryDirectory() as tmp:
        profile = Path(tmp, "profile").as_uri()
        target = "pdf:writer_web_pdf_Export" if src.suffix.lower() in (".html", ".htm") else "pdf"
        cmd = [exe, f"-env:UserInstallation={profile}", "--headless", "--norestore", "--convert-to", target,
               "--outdir", tmp, str(src)]
        try:
            subprocess.run(cmd, capture_output=True, timeout=timeout, check=False)
        except subprocess.TimeoutExpired:
            return None
        pdf = Path(tmp, src.with_suffix(".pdf").name)
        return pdf.read_bytes() if pdf.exists() and pdf.stat().st_size > 0 else None
