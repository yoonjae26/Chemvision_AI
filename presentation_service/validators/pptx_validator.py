"""PowerPoint quality assurance (spec §10.7, §14 stage 7).

Re-opens the saved file (so a corrupt package fails here, not in the classroom) and
checks: package validity, slide count and numbering, titles, text overflow,
partial object overlap, shapes outside the slide, missing/empty images,
unreadable formulas (raw ^, _ or LaTeX), font-size consistency, language tags /
East-Asian fonts, and speaker notes."""
import re
import zipfile
from pathlib import Path

from pptx import Presentation as Open
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.oxml.ns import qn

from presentation_service.layout import EMU_PER_INCH, text_height_in

IGNORE_PREFIX = ("bg_", "decor_")
RAW_FORMULA = re.compile(r"\^|(?<=[A-Za-z])_\d|\\\(|\\frac|\$\$|\*\*")
HANGUL = re.compile(r"[가-힯]")


def _in(v) -> float:
    return (v or 0) / EMU_PER_INCH


def _box(sh):
    return (_in(sh.left), _in(sh.top), _in(sh.left) + _in(sh.width), _in(sh.top) + _in(sh.height))


def _contains(a, b, tol=0.02) -> bool:
    return a[0] - tol <= b[0] and a[1] - tol <= b[1] and a[2] + tol >= b[2] and a[3] + tol >= b[3]


def _intersect(a, b, tol=0.03) -> bool:
    return min(a[2], b[2]) - max(a[0], b[0]) > tol and min(a[3], b[3]) - max(a[1], b[1]) > tol


def _frame_text(tf) -> tuple[str, float | None]:
    lines, size = [], None
    for p in tf.paragraphs:
        lines.append(("•  " if p._p.pPr is not None and p._p.pPr.find(qn("a:buChar")) is not None else "")
                     + "".join(r.text for r in p.runs))
        for r in p.runs:
            if r.font.size and size is None:
                size = r.font.size.pt
    return "\n".join(lines), size


def validate(path: Path, expected_slides: int | None = None, language: str | None = None) -> dict:
    errors: list[str] = []
    warnings: list[str] = []
    path = Path(path)
    if not path.exists() or path.stat().st_size == 0:
        return {"ok": False, "errors": ["file missing or empty"], "warnings": [], "stats": {}}
    try:
        with zipfile.ZipFile(path) as z:
            bad = z.testzip()
            if bad:
                errors.append(f"corrupt zip member {bad}")
            if "ppt/presentation.xml" not in z.namelist():
                errors.append("not a PowerPoint package")
        prs = Open(str(path))
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "errors": [f"cannot open: {e}"], "warnings": [], "stats": {}}

    sw, sh_ = _in(prs.slide_width), _in(prs.slide_height)
    n = len(prs.slides)
    if expected_slides is not None and n != expected_slides:
        errors.append(f"slide count {n} ≠ expected {expected_slides}")
    title_sizes, min_size, pictures, editable_text, notes = [], 99.0, 0, 0, 0
    lang_tag = {"ko": "ko-KR", "vi": "vi-VN", "en": "en-US"}.get(language or "", None)

    for i, slide in enumerate(prs.slides, 1):
        where = f"slide {i}"
        shapes = list(slide.shapes)
        names = [s.name for s in shapes]
        if "title" not in names:
            errors.append(f"{where}: no title")
        fn = next((s for s in shapes if s.name == "footer_number"), None)
        if i > 1 or fn is not None:
            if fn is None:
                errors.append(f"{where}: missing slide number")
            elif fn.text_frame.text.strip() != f"{i} / {n}":
                errors.append(f"{where}: wrong slide number '{fn.text_frame.text.strip()}'")
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame.text.strip():
            notes += 1
        else:
            warnings.append(f"{where}: no speaker notes")
        content = []
        for s in shapes:
            b = _box(s)
            if b[0] < -0.01 or b[1] < -0.01 or b[2] > sw + 0.01 or b[3] > sh_ + 0.01:
                errors.append(f"{where}: '{s.name}' extends beyond the slide")
            if s.shape_type == MSO_SHAPE_TYPE.PICTURE:
                pictures += 1
                try:
                    if not s.image.blob:
                        errors.append(f"{where}: empty image '{s.name}'")
                except Exception:  # noqa: BLE001
                    errors.append(f"{where}: missing image '{s.name}'")
            if s.has_text_frame and s.text_frame.text.strip():
                editable_text += 1
                txt, size = _frame_text(s.text_frame)
                if size:
                    min_size = min(min_size, size)
                    if s.name == "title" and i > 1:
                        title_sizes.append(size)
                    need = text_height_in(txt, _in(s.width) - _in(s.text_frame.margin_left) * 0 , size)
                    if need > _in(s.height) + 0.15 and s.text_frame.word_wrap is not False:
                        errors.append(f"{where}: text overflow in '{s.name}' ({need:.2f}in > {_in(s.height):.2f}in)")
                if RAW_FORMULA.search(txt):
                    errors.append(f"{where}: unreadable formula markup in '{s.name}'")
                for p in s.text_frame.paragraphs:
                    for r in p.runs:
                        rpr = r._r.find(qn("a:rPr"))
                        if lang_tag and (rpr is None or rpr.get("lang") != lang_tag):
                            errors.append(f"{where}: run without {lang_tag} language tag in '{s.name}'")
                            break
                        if HANGUL.search(r.text) and (rpr is None or rpr.find(qn("a:ea")) is None):
                            errors.append(f"{where}: Hangul text without East-Asian font in '{s.name}'")
                            break
            if s.has_table:
                tbl = s.table
                est = 0.0
                for row in tbl.rows:
                    hmax = 0.3
                    for ci, cell in enumerate(row.cells):
                        txt, size = _frame_text(cell.text_frame)
                        hmax = max(hmax, text_height_in(txt, _in(tbl.columns[ci].width) - 0.2, size or 18) + 0.1)
                    est += hmax
                if _in(s.top) + est > sh_ - 0.5:
                    errors.append(f"{where}: table too tall for the slide ({est:.2f}in)")
            if not s.name.startswith(IGNORE_PREFIX) and not s.name.startswith("footer_"):
                content.append((s.name, b))
        for a in range(len(content)):
            for c in range(a + 1, len(content)):
                (na, ba), (nb, bb) = content[a], content[c]
                if _intersect(ba, bb) and not (_contains(ba, bb) or _contains(bb, ba)):
                    errors.append(f"{where}: '{na}' overlaps '{nb}'")
    if title_sizes and max(title_sizes) - min(title_sizes) > 8:
        warnings.append(f"inconsistent title font sizes {min(title_sizes)}–{max(title_sizes)} pt")
    if min_size < 10:
        errors.append(f"font too small ({min_size} pt)")
    return {
        "ok": not errors,
        "errors": errors[:60],
        "warnings": warnings[:60],
        "stats": {"slides": n, "pictures": pictures, "editable_text_shapes": editable_text,
                  "slides_with_notes": notes, "min_font_pt": None if min_size == 99 else min_size,
                  "file_size": path.stat().st_size},
    }
