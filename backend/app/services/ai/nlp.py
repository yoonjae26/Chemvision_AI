"""Deterministic request analysis for the AI workflow (PRD §9.2):
language detection → intent classification → extraction of formulas/quantities,
so numerical questions are routed to the Chemistry Engine before any LLM call."""
import re
from dataclasses import dataclass, field

from app.repositories.datasets import fold, molecules
from app.services.chemistry.errors import ChemistryError
from app.services.chemistry.formula import parse_formula

_VI_CHARS = set("ăâđêôơưàảãáạằẳẵắặầẩẫấậèẻẽéẹềểễếệìỉĩíịòỏõóọồổỗốộờởỡớợùủũúụừửữứựỳỷỹýỵ")

NUM = r"(\d+(?:[.,]\d+)?(?:\s*(?:[x×*·]\s*10\s*\^?\s*(?:[-−]?\d+)|[eE][-−]?\d+))?)"
UNIT_RE = re.compile(NUM + r"\s*(mmol|mol|mg|kg|g|mL|ml|L|l|lít|lit|리터|그램|몰|particles?|molecules?|atoms?|phân tử|nguyên tử|hạt|개)(?![a-zA-Zà-ỹ])",
                     re.IGNORECASE)
TOKEN_RE = re.compile(r"[A-Z][A-Za-z0-9()\[\]·]*")

UNIT_MAP = {"mmol": "mmol", "mol": "mol", "몰": "mol", "mg": "mg", "kg": "kg", "g": "g", "그램": "g",
            "ml": "mL", "l": "L", "lít": "L", "lit": "L", "리터": "L"}
PARTICLE_UNITS = {"particle", "particles", "molecule", "molecules", "atom", "atoms", "phân tử", "nguyên tử", "hạt", "개"}

INTENT_WORDS = {
    "balance": ["balance", "cân bằng", "균형", "계수", "맞추"],
    "practice": ["practice question", "quiz me", "exercise", "bài tập", "câu hỏi luyện", "연습 문제", "문제 내", "문제를 내"],
    "molar_mass": ["molar mass", "khối lượng mol", "몰질량", "몰 질량", "phân tử khối", "molecular weight"],
    "concentration": ["concentration", "molarity", "nồng độ", "농도"],
    "particles": ["how many particles", "how many molecules", "number of molecules", "số phân tử", "분자 수", "입자 수", "몇 개"],
    "mass": ["mass of", "how many grams", "khối lượng", "질량", "몇 g", "몇 그램"],
}


@dataclass
class Analysis:
    language: str
    intent: str = "concept_explanation"
    formulas: list[str] = field(default_factory=list)
    quantities: list[dict] = field(default_factory=list)
    equation: str | None = None


def detect_language(text: str) -> str:
    if re.search(r"[가-힣]", text):
        return "ko"
    if any(c in _VI_CHARS for c in text.lower()):
        return "vi"
    return "en"


def _to_float(s: str) -> float:
    s = s.replace("−", "-").replace(" ", "").replace(",", ".")
    m = re.match(r"^([\d.]+)(?:[x×*·]10\^?(-?\d+))?$", s)
    if m:
        base = float(m.group(1))
        return base * (10 ** int(m.group(2))) if m.group(2) else base
    return float(s)


def extract_formulas(text: str) -> list[str]:
    found: list[str] = []
    for tok in TOKEN_RE.findall(text):
        tok = tok.rstrip("()[]·")
        if not tok:
            continue
        caps = sum(c.isupper() for c in tok)
        if not (any(c.isdigit() for c in tok) or caps >= 2):
            continue  # avoid reading words like "How", "In", "I" as formulas
        try:
            p = parse_formula(tok)
            if p.formula not in found:
                found.append(p.formula)
        except ChemistryError:
            # "FeSO4(FeSO4)" or "H2O(l)": retry the pieces around parentheses
            for part in re.split(r"[()]", tok):
                if len(part) > 1 and (any(c.isdigit() for c in part) or sum(c.isupper() for c in part) >= 2):
                    try:
                        pf = parse_formula(part).formula
                        if pf not in found:
                            found.append(pf)
                    except ChemistryError:
                        pass
            continue
    ft = f" {fold(text)} "
    for name, formula in molecules().name_index().items():
        if len(name) >= 3 and re.search(rf"(?<![a-z]){re.escape(name)}(?![a-z])", ft) and formula not in found:
            found.append(formula)
    return found


def extract_quantities(text: str) -> list[dict]:
    out = []
    for m in UNIT_RE.finditer(text):
        try:
            v = _to_float(m.group(1))
        except ValueError:
            continue
        u = m.group(2).lower()
        if u in PARTICLE_UNITS or u.rstrip("s") in PARTICLE_UNITS:
            out.append({"value": v, "unit": "particles", "kind": "particles"})
        else:
            unit = UNIT_MAP.get(u, u)
            kind = "mass" if unit in ("g", "mg", "kg") else "amount" if unit in ("mol", "mmol") else "volume"
            out.append({"value": v, "unit": unit, "kind": kind})
    return out


_SP = r"\d*[A-Z][A-Za-z0-9()\[\]·]*"
_LEFT_RE = re.compile(rf"((?:{_SP}\s*\+\s*)*{_SP})\s*$")
_RIGHT_RE = re.compile(rf"^\s*({_SP}(?:\s*\+\s*{_SP})*)")


def extract_equation(text: str) -> str | None:
    """Pull 'A + B -> C' out of a sentence in any language."""
    for arrow in ("->", "→", "=>", "⟶", "⇌", "="):
        if arrow not in text:
            continue
        left, _, right = text.partition(arrow)
        lm, rm = _LEFT_RE.search(left), _RIGHT_RE.search(right)
        if lm and rm:
            rhs = rm.group(1).strip().rstrip("?.!,")
            while rhs.endswith(")") and rhs.count(")") > rhs.count("("):  # "(2H2 + O2 -> 2H2O)?"
                rhs = rhs[:-1].rstrip()
            lhs = lm.group(1).strip()
            while lhs.startswith("(") and lhs.count("(") > lhs.count(")"):
                lhs = lhs[1:].lstrip()
            return f"{lhs} -> {rhs}"
    return None


_SUBSCRIPTS = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")


def normalize(text: str) -> str:
    """Unicode subscripts (H₂SO₄) -> ASCII digits so formulas/equations parse."""
    return text.translate(_SUBSCRIPTS)


def analyze(text: str, language: str | None = None) -> Analysis:
    text = normalize(text)
    a = Analysis(language=language or detect_language(text))
    low = text.lower()
    eq = extract_equation(text)
    if eq:
        a.equation = eq
        a.intent = "reaction_question"
    a.formulas = extract_formulas(text)
    a.quantities = extract_quantities(text)
    if a.intent == "reaction_question":
        return a
    if any(w in low for w in INTENT_WORDS["practice"]):
        a.intent = "practice_question"
    elif a.quantities and (a.formulas or any(q["kind"] in ("amount", "particles") for q in a.quantities)):
        a.intent = "numerical_calculation"
    elif any(w in low for w in INTENT_WORDS["molar_mass"]) and a.formulas:
        a.intent = "numerical_calculation"
    elif a.formulas:
        a.intent = "molecular_question"
    return a
