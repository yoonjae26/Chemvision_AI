"""Rich text for chemistry: real subscript/superscript runs (H₂O, 6.022 × 10²³),
per-run language tags and Latin + East-Asian fonts.  Everything stays editable."""
import re

from pptx.dml.color import RGBColor
from pptx.oxml.ns import qn
from pptx.util import Pt

from presentation_service.elements import SYMBOLS

LANG_TAG = {"ko": "ko-KR", "vi": "vi-VN", "en": "en-US"}
_SUB = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
_SUP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺", "0123456789-+")
_FORMULA = re.compile(r"^(\d*)((?:[A-Z][a-z]?\d*|\((?:[A-Z][a-z]?\d*)+\)\d*)+)$")
_TOKEN = re.compile(r"([A-Za-z0-9()]+)")
_POW = re.compile(r"10\^\(?(-?\d+)\)?")


def _is_formula(tok: str) -> bool:
    m = _FORMULA.match(tok)
    if not m or not re.search(r"[A-Za-z)]\d", m.group(2)):
        return False
    syms = re.findall(r"[A-Z][a-z]?", m.group(2))
    return all(s in SYMBOLS for s in syms)


def segments(text: str) -> list[tuple[str, str]]:
    """Split text into (kind, text) with kind in normal|sub|sup."""
    out: list[tuple[str, str]] = []

    def push(kind, s):
        if not s:
            return
        if out and out[-1][0] == kind:
            out[-1] = (kind, out[-1][1] + s)
        else:
            out.append((kind, s))

    text = _POW.sub(lambda m: "10\x00" + m.group(1).replace("-", "−") + "\x01", text)
    for part in re.split(r"(\x00[^\x01]*\x01)", text):
        if part.startswith("\x00"):
            push("sup", part[1:-1])
            continue
        chunks = []
        for c in _TOKEN.split(part):  # "M(H2O)" -> "M", "(", "H2O", ")" when the whole token is not a formula
            chunks.extend([c] if not _TOKEN.fullmatch(c or "-") or _is_formula(c) else re.split(r"([()])", c))
        for chunk in chunks:
            if _TOKEN.fullmatch(chunk or "-") and _is_formula(chunk):
                m = _FORMULA.match(chunk)
                push("normal", m.group(1))
                for piece in re.findall(r"[A-Za-z()]+|\d+", m.group(2)):
                    push("sub" if piece.isdigit() else "normal", piece)
            else:
                for ch in chunk:
                    if ch in "₀₁₂₃₄₅₆₇₈₉":
                        push("sub", ch.translate(_SUB))
                    elif ch in "⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺":
                        push("sup", ch.translate(_SUP).replace("-", "−"))
                    else:
                        push("normal", ch)
    return out


def plain(text: str) -> str:
    return "".join(s for _, s in segments(text))


def set_fonts(run, theme, lang: str):
    rpr = run._r.get_or_add_rPr()
    rpr.set("lang", LANG_TAG.get(lang, "en-US"))
    for tag, face in (("a:latin", theme.latin_font), ("a:ea", theme.ea_font), ("a:cs", theme.latin_font)):
        el = rpr.find(qn(tag))
        if el is None:
            el = rpr.makeelement(qn(tag), {})
            rpr.append(el)
        el.set("typeface", face)


def add_runs(paragraph, text: str, *, size: float, color: str, theme, lang: str, bold: bool = False,
             italic: bool = False):
    for kind, s in segments(text):
        r = paragraph.add_run()
        r.text = s
        f = r.font
        f.size = Pt(size)
        f.bold = bold
        f.italic = italic
        f.color.rgb = RGBColor.from_string(color)
        if kind != "normal":
            r._r.get_or_add_rPr().set("baseline", "-25000" if kind == "sub" else "30000")
        set_fonts(r, theme, lang)


def bullet(paragraph, color: str, char: str = "•", indent_emu: int = 285750):
    ppr = paragraph._p.get_or_add_pPr()
    ppr.set("marL", str(indent_emu))
    ppr.set("indent", str(-indent_emu))
    for tag in ("a:buClr", "a:buChar", "a:buNone", "a:buAutoNum"):
        for el in ppr.findall(qn(tag)):
            ppr.remove(el)
    clr = ppr.makeelement(qn("a:buClr"), {})
    srgb = clr.makeelement(qn("a:srgbClr"), {"val": color})
    clr.append(srgb)
    ppr.append(clr)
    ppr.append(ppr.makeelement(qn("a:buChar"), {"char": char}))
