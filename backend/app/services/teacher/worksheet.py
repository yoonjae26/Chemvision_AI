"""Printable worksheet generator (Teacher Mode).

Sections: key ideas with blanks (from the curated knowledge base), practice calculations
(numbers and answer key from the Chemistry Engine), short-answer questions, answer key.
Nothing is invented: blanked words are topic keywords that occur in the curated text, and
every numeric answer carries the engine steps that produced it.
"""
import random
import re
from html import escape

from app.repositories.datasets import knowledge
from app.services.chemistry import engine
from app.services.learning.export import _doc

L = {
    "title": {"en": "Worksheet", "ko": "학습지", "vi": "Phiếu học tập"},
    "name": {"en": "Name", "ko": "이름", "vi": "Họ tên"}, "class": {"en": "Class", "ko": "반", "vi": "Lớp"},
    "date": {"en": "Date", "ko": "날짜", "vi": "Ngày"},
    "blanks": {"en": "A. Key ideas — fill in the blanks", "ko": "A. 핵심 개념 — 빈칸 채우기",
               "vi": "A. Ý chính — điền vào chỗ trống"},
    "bank": {"en": "Word bank", "ko": "보기", "vi": "Từ gợi ý"},
    "calc": {"en": "B. Practice calculations (show your work)", "ko": "B. 계산 연습 (풀이 과정을 쓰세요)",
             "vi": "B. Bài tập tính toán (trình bày lời giải)"},
    "short": {"en": "C. Short answer", "ko": "C. 서술형", "vi": "C. Câu hỏi tự luận ngắn"},
    "key": {"en": "Answer key", "ko": "정답 및 풀이", "vi": "Đáp án và lời giải"},
    "work": {"en": "Work", "ko": "풀이", "vi": "Lời giải"},
    "answer": {"en": "Answer", "ko": "답", "vi": "Đáp số"},
    "mis": {"en": "Is this statement correct? Explain: ", "ko": "다음 설명이 옳은지 판단하고 이유를 쓰세요: ",
            "vi": "Phát biểu sau đúng hay sai? Giải thích: "},
    "engine": {"en": "Numbers verified by the ChemVision Chemistry Engine (IUPAC 2021 atomic weights).",
               "ko": "수치는 ChemVision 화학 엔진(IUPAC 2021 원자량)으로 검증되었습니다.",
               "vi": "Các số liệu được kiểm chứng bởi ChemVision Chemistry Engine (nguyên tử khối IUPAC 2021)."},
}
CALC = {
    "moles_from_mass": {"en": "How many moles are in {m} g of {f}?", "ko": "{f} {m} g은 몇 mol인가?",
                        "vi": "{m} g {f} có bao nhiêu mol?"},
    "mass_from_moles": {"en": "What is the mass of {n} mol of {f}?", "ko": "{f} {n} mol의 질량은 몇 g인가?",
                        "vi": "Khối lượng của {n} mol {f} là bao nhiêu gam?"},
    "molar_mass": {"en": "Calculate the molar mass of {f}.", "ko": "{f}의 몰질량을 구하시오.",
                   "vi": "Tính khối lượng mol của {f}."},
    "concentration": {"en": "{m} g of {f} is dissolved to make {v} L of solution. Find the molar concentration.",
                      "ko": "{f} {m} g을 녹여 {v} L 용액을 만들었다. 몰 농도를 구하시오.",
                      "vi": "Hòa tan {m} g {f} thành {v} L dung dịch. Tính nồng độ mol."},
}
TOPIC_FORMULAS = {
    "molar_concentration": (["NaCl", "NaOH", "C6H12O6", "KCl", "CuSO4"], ["concentration", "moles_from_mass"]),
    "molar_mass": (["H2O", "CO2", "H2SO4", "C6H12O6", "CaCO3", "NaHCO3"], ["molar_mass"]),
    "stoichiometry": (["H2O", "CO2", "NH3", "CH4", "O2"], ["moles_from_mass", "mass_from_moles"]),
}
DEFAULT_FORMULAS = (["H2O", "CO2", "NH3", "CH4", "NaCl", "C6H12O6", "H2SO4"],
                    ["moles_from_mass", "mass_from_moles", "molar_mass"])


class WorksheetError(ValueError):
    pass


def _blank_sentences(text: str, keywords: list[str], rng: random.Random, n: int) -> tuple[list[dict], list[str]]:
    sents = [s.strip() for s in re.split(r"(?<=[.!?。])\s+", text) if len(s.strip()) > 25]
    items, used = [], []
    def find(k: str, s: str):
        if re.search(r"[가-힣]", k):
            i = s.find(k)
            return (i, i + len(k)) if i >= 0 else None
        m = re.search(rf"(?<![\w]){re.escape(k)}(?:e?s)?(?![\w])", s, re.I)  # whole word, plural included
        return m.span() if m else None

    for s in sents:
        hits = sorted(((k, find(k, s)) for k in keywords if len(k) > 2 and k.lower() not in used),
                      key=lambda x: -len(x[0]))
        hits = [(k, sp) for k, sp in hits if sp]
        if not hits:
            continue
        k, (i, j) = hits[0]
        items.append({"text": s[:i] + "_" * max(8, j - i + 2) + s[j:], "answer": s[i:j]})
        used.append(k.lower())
        if len(items) == n:
            break
    bank = [x["answer"] for x in items]
    rng.shuffle(bank)
    return items, bank


def _calc(kind: str, f: str, rng: random.Random, lang: str) -> dict:
    m = rng.choice([4, 9, 10, 18, 22, 36, 44, 50, 58.5, 100])
    n = rng.choice([0.25, 0.5, 1.5, 2, 3])
    v = rng.choice([0.25, 0.5, 1, 2])
    r = {"moles_from_mass": lambda: engine.moles_from_mass(f, m), "mass_from_moles": lambda: engine.mass_from_moles(f, n),
         "molar_mass": lambda: engine.molar_mass(f),
         "concentration": lambda: engine.concentration(v, "L", formula=f, mass=m)}[kind]()
    return {"kind": kind, "question": CALC[kind][lang].format(f=f, m=m, n=n, v=v),
            "answer": r["result"]["display"], "value": r["result"]["value"], "unit": r["result"]["unit"],
            "formula_used": r.get("formula_used", ""),
            "steps": [s["expression"] for s in r.get("steps", []) if s.get("expression")]}


def generate(topic: str, language: str = "en", level: str = "high_school", blanks: int = 5, calculations: int = 4,
             short_answers: int = 2, seed: int | None = None) -> dict:
    kb = knowledge()
    tp = kb.by_id.get(topic)
    if not tp:
        raise WorksheetError(f"unknown topic '{topic}'")
    rng = random.Random(seed if seed is not None else f"{topic}:{language}:{level}")
    c = tp["content"].get(language) or tp["content"]["en"]
    text = " ".join(x for x in [c.get("summary"), (c.get("levels") or {}).get(level), c.get("scientific_concept")] if x)
    kws = tp.get("keywords", {}).get(language, [])
    fill, bank = _blank_sentences(text, kws, rng, blanks)
    formulas, kinds = TOPIC_FORMULAS.get(topic, DEFAULT_FORMULAS)
    calcs, seen = [], set()
    for i in range(calculations * 4):
        if len(calcs) == calculations:
            break
        q = _calc(kinds[i % len(kinds)], rng.choice(formulas), rng, language)
        if q["question"] not in seen:
            seen.add(q["question"])
            calcs.append(q)
    shorts = []
    if c.get("follow_up_question"):
        shorts.append({"question": c["follow_up_question"], "answer": c.get("scientific_concept", "")[:400]})
    if c.get("misconception"):
        shorts.append({"question": L["mis"][language] + c["misconception"].split(".")[0].strip() + ".",
                       "answer": c["misconception"]})
    if c.get("example"):
        shorts.append({"question": {"en": "Give one example and explain it:", "ko": "예를 하나 들고 설명하시오:",
                                    "vi": "Nêu một ví dụ và giải thích:"}[language] + " " + c["title"],
                       "answer": c["example"]})
    return {"topic": topic, "title": f"{c['title']} — {L['title'][language]}", "language": language,
            "educational_level": level, "fill_in": fill, "word_bank": bank, "calculations": calcs,
            "short_answers": shorts[:short_answers], "verified_by": "chemvision-engine"}


_FORMULA = re.compile(r"(?<![\w])(?:[A-Z][a-z]?\d*|\((?:[A-Z][a-z]?\d*)+\)\d*){2,}(?![\w])")


def fx(text: str) -> str:
    """Escape text and write formula subscripts (C6H12O6 → C<sub>6</sub>H<sub>12</sub>O<sub>6</sub>)."""
    out, last = [], 0
    for m in _FORMULA.finditer(text):
        if not re.search(r"\d", m.group()):
            continue
        out.append(escape(text[last:m.start()]))
        out.append(re.sub(r"(?<=[A-Za-z)])(\d+)", r"<sub>\1</sub>", escape(m.group())))
        last = m.end()
    out.append(escape(text[last:]))
    return "".join(out)


def worksheet_html(ws: dict, show_answers: bool = True, pdf: bool = False) -> str:
    """Printable worksheet.  pdf=True: no print button, ruled answer lines instead of boxes
    (LibreOffice Writer/Web ignores CSS box heights)."""
    lang = ws["language"]
    space = (lambda n: "<p>" + "<br>".join(["_" * 70] * n) + "</p>") if pdf else         (lambda n: f"<div class='box' style='height:{n * 30}px'></div>")
    h = (f"<h1>{escape(ws['title'])}</h1><p class='meta'>{L['name'][lang]}: ____________ &nbsp; "
         f"{L['class'][lang]}: ______ &nbsp; {L['date'][lang]}: ______</p>")
    if ws["fill_in"]:
        h += f"<h2>{L['blanks'][lang]}</h2><div class='box'><b>{L['bank'][lang]}:</b> " + \
             " · ".join(escape(w) for w in ws["word_bank"]) + "</div><ol>" + \
             "".join(f"<li>{fx(x['text'])}</li>" for x in ws["fill_in"]) + "</ol>"
    if ws["calculations"]:
        h += f"<h2>{L['calc'][lang]}</h2><ol>" + "".join(
            f"<li>{fx(x['question'])}{space(3)}</li>" for x in ws["calculations"]
        ) + "</ol>"
    if ws["short_answers"]:
        h += f"<h2>{L['short'][lang]}</h2><ol>" + "".join(
            f"<li>{fx(x['question'])}{space(2)}</li>" for x in ws["short_answers"]
        ) + "</ol>"
    if show_answers:
        h += f"<div style='page-break-before:always'></div><h2>{L['key'][lang]}</h2>"
        if ws["fill_in"]:
            h += "<p><b>A.</b> " + "; ".join(f"{i}. {escape(x['answer'])}" for i, x in enumerate(ws["fill_in"], 1)) + "</p>"
        if ws["calculations"]:
            h += "<p><b>B.</b></p><ol>" + "".join(
                f"<li><b>{L['answer'][lang]}: {fx(x['answer'])}</b><br><small>{fx(x['formula_used'])} — "
                f"{fx(' → '.join(x['steps']))}</small></li>" for x in ws["calculations"]) + "</ol>"
        if ws["short_answers"]:
            h += "<p><b>C.</b></p><ol>" + "".join(f"<li>{escape(x['answer'])}</li>" for x in ws["short_answers"]) + "</ol>"
        h += f"<p class='meta'>{L['engine'][lang]}</p>"
    doc = _doc(ws["title"], h, lang)
    if pdf:
        doc = re.sub(r"<p class='noprint'>.*?</p>", "", doc, count=1, flags=re.S)
    return doc
