"""Text measurement shared by the renderer (to choose font sizes) and the validator
(to detect overflow).  A conservative width model: Hangul/CJK glyphs ≈ 1.0 em,
Latin glyphs ≈ 0.55 em, spaces ≈ 0.3 em; line height ≈ 1.25 em."""
import math
import re

EMU_PER_INCH = 914400
LINE_HEIGHT = 1.25
_SUB_SUP = re.compile(r"[₀-₉⁰-⁹⁻⁺]")


def char_em(ch: str) -> float:
    o = ord(ch)
    if 0x1100 <= o <= 0x11FF or 0x3000 <= o <= 0x9FFF or 0xAC00 <= o <= 0xD7AF or 0xFF00 <= o <= 0xFFEF:
        return 1.0
    if ch == " ":
        return 0.3
    if ch in "mwMW@%":
        return 0.85
    if ch.isupper() or ch.isdigit():
        return 0.62
    return 0.52


def text_width_in(text: str, pt: float) -> float:
    return sum(char_em(c) for c in text) * pt / 72


def lines_needed(text: str, width_in: float, pt: float) -> int:
    """Greedy word wrap; returns number of rendered lines."""
    total = 0
    usable = max(width_in - 0.2, 0.3)  # text-frame insets
    for para in text.split("\n"):
        words = re.split(r"(\s+)", para) if para else [""]
        line_w, n = 0.0, 1
        for w in words:
            ww = text_width_in(w, pt)
            if line_w + ww > usable and line_w > 0 and not w.isspace():
                n += 1
                line_w = ww if ww <= usable else ww % usable
                n += int(ww // usable) if ww > usable else 0
            else:
                line_w += ww
        total += n
    return total


def text_height_in(text: str, width_in: float, pt: float, para_space_pt: float = 0) -> float:
    paras = text.count("\n") + 1
    return lines_needed(text, width_in, pt) * pt * LINE_HEIGHT / 72 + (paras - 1) * para_space_pt / 72 + 0.12


def fits(text: str, width_in: float, height_in: float, pt: float, para_space_pt: float = 0) -> bool:
    return text_height_in(text, width_in, pt, para_space_pt) <= height_in


def fit_size(text: str, width_in: float, height_in: float, max_pt: float, min_pt: float = 11,
             para_space_pt: float = 0) -> float:
    pt = max_pt
    while pt > min_pt and not fits(text, width_in, height_in, pt, para_space_pt):
        pt -= 1
    return pt


def ceil_div(a: int, b: int) -> int:
    return math.ceil(a / b)
