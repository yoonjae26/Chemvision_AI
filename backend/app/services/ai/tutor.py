"""AI Chemistry Tutor orchestration (PRD §9.2):

  input → language / level → intent → retrieve verified content → Chemistry Engine
        → LLM explanation (validated JSON, controlled retry) → output validation → response

If no LLM is configured, or the LLM fails, the tutor answers from verified content
and engine results only ("offline" mode) so basic tools never break (NFR Reliability).
"""
import re
import json
import logging
import random

from app.prompts.registry import render
from app.repositories.datasets import elements, hangul_hit, knowledge, molecules
from app.schemas.ai import TutorAnswer
from app.services.ai import nlp, scope
from app.services.ai.providers import ProviderError, call_validated, get_provider
from app.services.ai.texts import step_text, t
from app.services.ai.tools import trace_from_calc
from app.services.rag import index as rag_index
from app.services.chemistry import engine, equation
from app.services.chemistry.errors import ChemistryError

log = logging.getLogger("chemvision.ai")


# ---------------- engine routing ----------------

def run_engine(a: nlp.Analysis, text: str) -> dict | None:
    """Route a numerical/reaction question to the deterministic engine. Returns the
    engine result (with `calculation_type`) or None."""
    if re.search(r"(?<![a-z])p(?:o)?h(?![a-z])", text.lower()):
        return None  # pH is outside the engine's verified scope: never answer it with an unrelated quantity
    try:
        if a.intent == "reaction_question" and a.equation:
            bal = equation.balance(a.equation)
            mass_q = next((q for q in a.quantities if q["kind"] in ("mass", "amount")), None)
            known = next((f for f in a.formulas if any(s["formula"] == f for s in bal["reactants"] + bal["products"])), None)
            if mass_q and known:
                st = equation.stoichiometry(a.equation, known, mass_q["value"], mass_q["unit"])
                st["calculation_type"] = "stoichiometry"
                st["balance"] = bal
                return st
            bal["calculation_type"] = "equation_balance"
            return bal
        if a.intent != "numerical_calculation":
            return None
        f = a.formulas[0] if a.formulas else None
        q = {k: next((x for x in a.quantities if x["kind"] == k), None) for k in ("mass", "amount", "volume", "particles")}
        low = text.lower()
        if q["volume"] and (q["amount"] or (q["mass"] and f)):
            if q["amount"]:
                return engine.concentration(q["volume"]["value"], q["volume"]["unit"], moles=q["amount"]["value"],
                                            amount_unit=q["amount"]["unit"], formula=f)
            return engine.concentration(q["volume"]["value"], q["volume"]["unit"], formula=f,
                                        mass=q["mass"]["value"], mass_unit=q["mass"]["unit"])
        if q["mass"] and f:
            return engine.moles_from_mass(f, q["mass"]["value"], q["mass"]["unit"])
        if q["amount"]:
            wants_particles = any(w in low for w in nlp.INTENT_WORDS["particles"]) or not f
            if f and not wants_particles:
                return engine.mass_from_moles(f, q["amount"]["value"], q["amount"]["unit"])
            return engine.particles_from_moles(q["amount"]["value"], q["amount"]["unit"], formula=f)
        if q["particles"]:
            return engine.moles_from_particles(q["particles"]["value"])
        if f:
            return engine.molar_mass(f)
    except ChemistryError as e:
        return {"calculation_type": "error", "error": e.to_dict()}
    return None


# ---------------- offline (verified-content) answer ----------------

def _topic_content(topic: dict, lang: str) -> dict:
    return topic["content"].get(lang) or topic["content"]["en"]


CATEGORY_L10N = {
    "alkali_metal": {"en": "alkali metal", "ko": "알칼리 금속", "vi": "kim loại kiềm"},
    "alkaline_earth_metal": {"en": "alkaline earth metal", "ko": "알칼리 토금속", "vi": "kim loại kiềm thổ"},
    "transition_metal": {"en": "transition metal", "ko": "전이 금속", "vi": "kim loại chuyển tiếp"},
    "post_transition_metal": {"en": "post-transition metal", "ko": "전이후 금속", "vi": "kim loại yếu"},
    "metalloid": {"en": "metalloid", "ko": "준금속", "vi": "á kim"},
    "nonmetal": {"en": "nonmetal", "ko": "비금속", "vi": "phi kim"},
    "halogen": {"en": "halogen", "ko": "할로젠", "vi": "halogen"},
    "noble_gas": {"en": "noble gas", "ko": "18족 원소(비활성 기체)", "vi": "khí hiếm"},
    "lanthanide": {"en": "lanthanide", "ko": "란타넘족", "vi": "họ Lantan"},
    "actinide": {"en": "actinide", "ko": "악티늄족", "vi": "họ Actini"},
}


ELEMENT_PROPERTY_WORDS = [
    "atomic number", "atomic mass", "electron configuration", "group", "period", "symbol", "valence", "element",
    "원자 번호", "원자번호", "원자량", "전자 배치", "족", "주기", "원소 기호", "원소",
    "số hiệu", "nguyên tử khối", "cấu hình electron", "nhóm", "chu kì", "chu kỳ", "kí hiệu", "ký hiệu", "nguyên tố"]


def find_element(text: str) -> dict | None:
    """An element-property question naming one element (\"atomic number of oxygen\", \"산소의 원자 번호\")."""
    low = text.lower()
    if not any(w in low for w in ELEMENT_PROPERTY_WORDS):
        return None
    hits = []
    for e in elements().by_number.values():
        for n in e["name"].values():
            n = n.lower()
            if hangul_hit(n, low) if re.search(r"[가-힣]", n) else \
                    re.search(rf"(?<![a-zà-ỹđ]){re.escape(n)}(?![a-zà-ỹđ])", low):
                hits.append((len(n), e))
    if not hits:
        return None
    return max(hits, key=lambda x: x[0])[1]


def element_answer(e: dict, lang: str) -> TutorAnswer:
    """Explanation assembled only from the verified element record."""
    kb = knowledge()
    cat = CATEGORY_L10N.get(e["category"], {}).get(lang, e["category"])
    group = t("element_group", lang, g=e["group"]) if e.get("group") else ""
    mass = f"{e['atomic_mass']}" + (" (mass number of longest-lived isotope)" if e.get("atomic_mass_is_estimate") else "")
    related = [kb.by_id[x]["content"].get(lang, kb.by_id[x]["content"]["en"])["title"]
               for x in ("atomic_structure", "electron_configuration", "periodic_table") if x in kb.by_id]
    return TutorAnswer(
        short_explanation=t("element_intro", lang, name=e["name"].get(lang, e["name"]["en"]), symbol=e["symbol"],
                            z=e["atomic_number"], category=cat, period=e["period"], group=group, mass=mass),
        scientific_concept=t("element_concept", lang, symbol=e["symbol"], z=e["atomic_number"],
                             shells="-".join(map(str, e["shells"])), config=e["electron_configuration"],
                             valence=e["shells"][-1]),
        example=(e.get("chemical_properties", {}).get(lang, "") + " " +
                 (t("element_example", lang, ox=", ".join(f"{x:+d}" if x else "0" for x in e["oxidation_states"]))
                  if e.get("oxidation_states") else "")).strip(),
        follow_up_question=t("element_followup", lang), related_topics=related)


def offline_answer(a: nlp.Analysis, calc: dict | None, topics: list[dict], lang: str, level: str) -> TutorAnswer:
    kb = knowledge()
    topic = topics[0] if topics else None
    tc = _topic_content(topic, lang) if topic else None
    related = [_topic_content(kb.by_id[r], lang)["title"] for r in (topic or {}).get("related_topics", []) if r in kb.by_id]

    if calc and calc.get("calculation_type") == "error":
        err = calc["error"]
        return TutorAnswer(short_explanation=err["message"], uncertainty=err["message"],
                           related_topics=related)

    if calc and calc.get("calculation_type") in ("equation_balance", "stoichiometry"):
        bal = calc.get("balance", calc)
        lib = bal.get("library_reaction")
        concept = t("eq_concept", lang)
        if lib:
            concept += " " + t("eq_verified", lang, type=lib["type"].replace("_", " "),
                               conditions=lib["conditions"].get(lang, lib["conditions"]["en"]))
        steps = [step_text(s, lang) for s in bal["steps"]] + [step_text(s, lang) for s in calc.get("steps", [])
                                                              if calc.get("calculation_type") == "stoichiometry"]
        intro = t("eq_intro", lang, eq=bal["balanced_equation"])
        if calc.get("calculation_type") == "stoichiometry":
            intro += " " + "; ".join(f"{s['formula']}: {engine.fmt(s['moles'])} mol = {engine.fmt(s['mass_g'])} g"
                                     for s in calc["species"])
        return TutorAnswer(
            short_explanation=intro,
            scientific_concept=concept, formula=calc.get("formula_used", ""),
            example=(lib["explanation"].get(lang, lib["explanation"]["en"]) if lib else ""),
            steps=steps, common_misunderstanding=t("eq_misconception", lang),
            follow_up_question=t("eq_followup", lang), uncertainty=t("eq_feasibility", lang),
            related_topics=related)

    if calc:
        steps = [step_text(s, lang) for s in calc.get("steps", [])]
        return TutorAnswer(
            short_explanation=t("calc_intro", lang, result=calc["result"]["display"]),
            scientific_concept=(tc["scientific_concept"] + " " if tc else "") + t("calc_concept", lang, formula=calc["formula_used"]),
            formula=calc["formula_used"], example=tc["example"] if tc else "", steps=steps,
            common_misunderstanding=tc["misconception"] if tc else t("calc_misconception", lang),
            follow_up_question=t("calc_followup", lang),
            analogies=[tc["analogy"]] if tc and tc.get("analogy") else [], related_topics=related)

    if a.intent == "practice_question":
        qs = kb.questions_for(topic["id"] if topic else None, level)
        if qs:
            q = random.choice(qs)
            opts = q["options"].get(lang, q["options"]["en"])
            return TutorAnswer(
                short_explanation=t("practice_intro", lang) + "\n\n" + q["question"].get(lang, q["question"]["en"]),
                steps=[f"{chr(65 + i)}. {o}" for i, o in enumerate(opts)],
                follow_up_question=t("practice_followup", lang), related_topics=related)

    if a.intent == "molecular_question" and a.formulas and \
            (not topic or any(m["formula"] == a.formulas[0] for m in molecules().molecules)):
        f = a.formulas[0]
        mol = next((m for m in molecules().molecules if m["formula"] == f), None)
        mm = engine.molar_mass(f)
        if mol:
            intro = t("molecule_intro", lang, name=mol["name"].get(lang, mol["name"]["en"]), formula=f,
                      mm=mm["molar_mass_g_mol"], desc=mol["description"].get(lang, mol["description"]["en"]))
        else:
            atoms = ", ".join(f"{c['count']} {c['symbol']}" for c in mm["contributions"])
            intro = t("formula_intro", lang, formula=f, atoms=atoms, mm=mm["molar_mass_g_mol"])
        return TutorAnswer(short_explanation=intro, formula="M = Σ (atomic_mass_i × atom_count_i)",
                           steps=[step_text(s, lang) for s in mm["steps"]], related_topics=related)

    if tc:
        return TutorAnswer(
            short_explanation=tc["summary"], scientific_concept=tc["levels"].get(level, tc["summary"]),
            example=tc.get("example", ""), formula=tc.get("formula", ""),
            common_misunderstanding=tc.get("misconception", ""), follow_up_question=tc.get("follow_up_question", ""),
            analogies=[tc["analogy"]] if tc.get("analogy") else [], related_topics=related)

    titles = ", ".join(_topic_content(x, lang)["title"] for x in kb.topics[:8])
    return TutorAnswer(short_explanation=t("no_source", lang), scientific_concept=t("no_source_hint", lang, topics=titles),
                       uncertainty=t("no_source", lang))


# ---------------- LLM answer ----------------

def _verified_context(topics: list[dict], calc: dict | None, lang: str, level: str) -> str:
    parts = []
    for tp in topics:
        c = _topic_content(tp, lang)
        parts.append(json.dumps({"topic": tp["id"], "title": c["title"], "summary": c["summary"],
                                 "explanation_for_level": c["levels"].get(level), "scientific_concept": c["scientific_concept"],
                                 "formula": c.get("formula"), "example": c.get("example"),
                                 "misconception": c.get("misconception"), "analogy_(simplification)": c.get("analogy")},
                                ensure_ascii=False))
    ctx = "VERIFIED CONTEXT:\n" + ("\n".join(parts) if parts else "(none found — be careful and state limitations)")
    if calc:
        slim = {k: calc[k] for k in ("calculation_type", "inputs", "formula_used", "result", "balanced_equation",
                                     "molar_mass_g_mol", "moles", "particles", "species", "validity", "error",
                                     "classification") if k in calc}
        slim["steps"] = [s.get("expression", s.get("description")) for s in calc.get("steps", [])]
        ctx += "\n\nCHEMISTRY ENGINE RESULT (authoritative, do not change these numbers):\n" + json.dumps(slim, ensure_ascii=False)
    return ctx


def validate_against_engine(ans: TutorAnswer, calc: dict | None) -> list[str]:
    """Output validation: the LLM must not contradict the engine. If the verified
    result does not appear in its text, we flag it (UI always shows the engine card)."""
    issues = []
    if calc and calc.get("result"):
        blob = json.dumps(ans.model_dump(), ensure_ascii=False)
        disp = calc["result"]["display"].split(" ")[0]
        if disp not in blob and str(calc["result"]["value"]) not in blob:
            issues.append("engine_result_not_quoted")
    if calc and calc.get("balanced_equation"):
        blob = json.dumps(ans.model_dump(), ensure_ascii=False).replace(" ", "")
        if calc["balanced_equation"].replace(" ", "").replace("->", "") not in blob.replace("->", "").replace("→", ""):
            issues.append("balanced_equation_not_quoted")
    return issues


def answer(message: str, language: str, level: str, history: list[dict] | None = None,
           prompt_version: str | None = None, force_offline: bool = False, context: dict | None = None) -> dict:
    message = nlp.normalize(message)
    a = nlp.analyze(message, language)
    detected = nlp.detect_language(message)
    topics = knowledge().retrieve(message, language)
    try:
        rag = rag_index.search(message, language, k=3, concept_ids=[tp["id"] for tp in topics])
    except Exception as e:  # noqa: BLE001 — never let retrieval break the tutor
        log.warning("RAG search failed: %s", e)
        rag = {"reliable": False, "evidence": [], "method": "error"}
    evidence = rag["evidence"]
    calc = run_engine(a, message)
    element = elements().by_number.get(int((context or {}).get("element") or 0))
    if not element and a.intent not in ("numerical_calculation", "reaction_question"):
        element = find_element(message)
    if element:
        a.intent = "element_question"
    guard = scope.classify(message, topics=topics, calc=calc, formulas=a.formulas, equation=a.equation,
                           quantities=a.quantities, element=element, rag_reliable=rag["reliable"])
    if guard:
        msg = scope.MESSAGES[guard][language]
        ans = TutorAnswer(short_explanation=msg, uncertainty=msg if guard == "out_of_domain" else None)
        return {"answer": msg, "structured": ans.model_dump(), "language": language, "detected_language": detected,
                "educational_level": level, "intent": guard, "calculation": None, "sources": [],
                "related_topics": [], "simulation": None, "mode": "guard", "model": None, "token_usage": None,
                "latency_ms": None, "validation_issues": [], "tool_calls": [],
                "retrieval": {"method": rag["method"], "reliable": rag["reliable"], "evidence_count": 0}}
    provider = None if force_offline else get_provider()
    mode, model, tokens, latency, issues = "offline", None, None, None, []
    ans = None
    if provider:
        system = render("tutor", prompt_version, language=language, level=level)
        ctx = _verified_context(topics, calc, language, level)
        if evidence:
            ctx += ("\n\nRETRIEVED EVIDENCE (cite as [S1], [S2]… only when you use it; never invent sources):\n"
                    + "\n".join(f"[{e['citation']}] {e['title']}"
                                + (f" (p. {e['page_number']})" if e['page_number'] else "")
                                + f": {e['content'][:700]}" for e in evidence))
        if element:
            ctx += "\n\nVERIFIED ELEMENT DATA (use these values exactly):\n" + json.dumps(element, ensure_ascii=False)
        user = f"STUDENT QUESTION:\n{message}\n\n{ctx}"
        msgs = [*(history or [])[-6:], {"role": "user", "content": user}]
        try:
            ans, res = call_validated(provider, system, msgs, TutorAnswer)
            mode, model, tokens, latency = "llm", res.model, res.tokens, res.latency_ms
            issues = validate_against_engine(ans, calc)
            issues += _check_citations(ans, {e["citation"] for e in evidence})
        except ProviderError as e:
            log.error("AI tutor fell back to offline mode: %s", e)
            issues = ["llm_unavailable"]
    if ans is None:
        ans = element_answer(element, language) if element else offline_answer(a, calc, topics, language, level)
    kb = knowledge()
    sources = [{"type": "knowledge_base", "id": tp["id"], "title": _topic_content(tp, language)["title"],
                "note": kb.source_note} for tp in topics]
    if element:
        sources.append({"type": "element_dataset", "id": element["symbol"],
                        "title": "ChemVision element dataset (IUPAC atomic weights; mendeleev)"})
    for e in evidence:
        sources.append({"type": "document", "citation": e["citation"], "id": e["chunk_id"], "title": e["title"],
                        "page": e["page_number"], "section": e["section_title"], "url": e["source_url"],
                        "license": e["source_license"], "language": e["language"]})
    if calc and calc.get("calculation_type") != "error":
        sources.append({"type": "chemistry_engine", "id": calc.get("calculation_type"),
                        "title": "ChemVision Chemistry Engine (IUPAC atomic weights)"})
    return {
        "answer": compose_text(ans, language),
        "structured": ans.model_dump(),
        "language": language, "detected_language": detected, "educational_level": level,
        "intent": a.intent, "calculation": calc,
        "sources": sources,
        "related_topics": ans.related_topics,
        "simulation": topics[0].get("simulation") if topics else None,
        "mode": mode, "model": model, "token_usage": tokens, "latency_ms": latency,
        "validation_issues": issues,
        "tool_calls": trace_from_calc(calc),
        "retrieval": {"method": rag["method"], "reliable": rag["reliable"], "evidence_count": len(evidence)},
    }


_CITE = re.compile(r"\[(S\d+)\]")


def _check_citations(ans: TutorAnswer, valid: set[str]) -> list[str]:
    """Citation validation (spec §7.5 step 10): markers must refer to retrieved evidence;
    invented ones are removed from the answer and reported."""
    bad: set[str] = set()
    for field in ("short_explanation", "scientific_concept", "example"):
        txt = getattr(ans, field) or ""
        for m in _CITE.findall(txt):
            if m not in valid:
                bad.add(m)
        if bad:
            setattr(ans, field, _CITE.sub(lambda m: "" if m.group(1) in bad else m.group(0), txt))
    return [f"invalid_citation:{b}" for b in sorted(bad)]


HEAD = {
    "concept": {"en": "Scientific concept", "ko": "과학 개념", "vi": "Khái niệm khoa học"},
    "example": {"en": "Example", "ko": "예시", "vi": "Ví dụ"},
    "formula": {"en": "Formula", "ko": "공식", "vi": "Công thức"},
    "steps": {"en": "Step by step", "ko": "단계별 풀이", "vi": "Từng bước"},
    "mis": {"en": "Common misunderstanding", "ko": "흔한 오해", "vi": "Hiểu lầm thường gặp"},
    "analogy": {"en": "Simplified analogy (not a precise model)", "ko": "단순화한 비유(정밀한 모델 아님)", "vi": "Phép so sánh đơn giản hóa (không phải mô hình chính xác)"},
    "follow": {"en": "Check your understanding", "ko": "이해도 확인", "vi": "Kiểm tra hiểu biết"},
    "limit": {"en": "Limitation", "ko": "한계", "vi": "Giới hạn"},
}


def compose_text(a: TutorAnswer, lang: str) -> str:
    h = lambda k: HEAD[k].get(lang, HEAD[k]["en"])  # noqa: E731
    out = [a.short_explanation]
    if a.scientific_concept:
        out.append(f"**{h('concept')}:** {a.scientific_concept}")
    if a.formula:
        out.append(f"**{h('formula')}:** `{a.formula}`")
    if a.steps:
        out.append(f"**{h('steps')}:**\n" + "\n".join(f"{i + 1}. {s}" for i, s in enumerate(a.steps)))
    if a.example:
        out.append(f"**{h('example')}:** {a.example}")
    for an in a.analogies:
        out.append(f"**{h('analogy')}:** {an}")
    if a.common_misunderstanding:
        out.append(f"**{h('mis')}:** {a.common_misunderstanding}")
    if a.follow_up_question:
        out.append(f"**{h('follow')}:** {a.follow_up_question}")
    if a.uncertainty:
        out.append(f"**{h('limit')}:** {a.uncertainty}")
    return "\n\n".join(out)
