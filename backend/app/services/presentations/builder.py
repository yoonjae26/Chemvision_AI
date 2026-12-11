"""AI Presentation Generator pipeline (spec §10.2, §14).

  Stage 1  plan_outline      teacher settings → editable outline (no PowerPoint yet)
  Stage 2  retrieval         knowledge base + molecule/reaction libraries (+ references)
  Stage 3  validation        every formula parsed, every equation re-balanced, numbers from the engine
  Stage 4  slide generation  structured JSON validated by the strict pydantic schema
  Stage 5  assets            RDKit molecule depictions, element shell data
  Stage 6+ rendering / QA    presentation_service (independent of the LLM)

The optional LLM step only rewrites wording of concept/summary slides and is
re-validated; structural content (equations, numbers, molecules, quiz keys)
never comes from the LLM.
"""
import logging
import math
import re
from pathlib import Path

from presentation_service.assets.molecules import AssetError, molecule_png
from presentation_service.renderers.text import _is_formula
from presentation_service.schema import Outline, OutlineItem, Presentation, Slide

from app.repositories.datasets import elements, knowledge, molecules, reactions
from app.schemas.presentation import PresentationConfig
from app.services.ai.generators import find_topic, generate_quiz
from app.services.ai.texts import step_text
from app.services.chemistry import engine, equation
from app.services.chemistry.errors import ChemistryError
from app.services.presentations.content import REFERENCES, T, TOPIC_RESOURCES, t

log = logging.getLogger("chemvision.presentations")
LEVELS = {"middle_school": {"en": "Middle school", "ko": "중학교", "vi": "THCS"},
          "high_school": {"en": "High school", "ko": "고등학교", "vi": "THPT"},
          "university": {"en": "University", "ko": "대학교", "vi": "Đại học"}}


class PresentationError(ValueError):
    pass


# ------------------------------------------------------------------ helpers
def _loc(v, lang):
    return v.get(lang) or v.get("en") if isinstance(v, dict) else v


def clip(text: str, limit: int) -> tuple[str, str]:
    """Cut at a sentence boundary ≤ limit; returns (visible, remainder-for-notes)."""
    text = (text or "").strip()
    if len(text) <= limit:
        return text, ""
    parts = re.split(r"(?<=[.!?。])\s+", text)
    out = ""
    for i, p in enumerate(parts):
        if len(out) + len(p) + 1 > limit:
            if not out:  # one very long sentence: cut at a word
                cut = text[:limit - 1].rsplit(" ", 1)[0]
                return cut + "…", text[len(cut):].strip()
            return out.strip(), " ".join(parts[i:])
        out += p + " "
    return out.strip(), ""


def sentences(text: str, n: int, limit: int = 118) -> list[str]:
    out = []
    for s in re.split(r"(?<=[.!?。])\s+", (text or "").strip()):
        s = s.strip()
        if s:
            out.append(clip(s, limit)[0])
        if len(out) == n:
            break
    return out


def notes(lang: str, **parts) -> str:
    order = ["explain", "detail", "example", "ask", "misc", "answer", "source"]
    lines = [f"[{t('notes_' + k, lang)}] {parts[k]}" for k in order if parts.get(k)]
    if parts.get("engine"):
        lines.append(t("notes_engine", lang))
    lines.append(t("notes_review", lang))
    return "\n\n".join(lines)[:2990]


def _topic(cfg: PresentationConfig) -> dict:
    tp = find_topic(cfg.topic, cfg.language)
    if not tp:
        raise PresentationError(f"unknown topic '{cfg.topic}'. Choose one of: {', '.join(knowledge().by_id)}")
    return tp


# ------------------------------------------------------------------ stage 1
def plan_outline(cfg: PresentationConfig) -> Outline:
    tp = _topic(cfg)
    lang = cfg.language
    c = _loc(tp["content"], lang)
    res = TOPIC_RESOURCES.get(tp["id"], {})
    cand: list[tuple[int, OutlineItem]] = []  # (priority 0 = must keep, higher = drop first)

    def add(p, type_, title, focus=None):
        cand.append((p, OutlineItem(type=type_, title=clip(title, 70)[0], focus=focus)))

    add(0, "title", c["title"])
    add(0, "learning_objectives", t("objectives", lang))
    add(0, "concept", t("what_is", lang, t=c["title"]), "concept:summary")
    for k, sym in enumerate(res.get("atoms", [])[:2]):
        el = elements().by_symbol[sym]
        add(1 if k == 0 else 2, "diagram", t("atom_of", lang, n=_loc(el["name"], lang)), f"atom:{sym}")
    add(1, "concept", t("concept", lang), "concept:scientific")
    if c.get("formula"):
        add(1, "formula", t("formula", lang), "formula")
    if cfg.include_molecular_diagrams:
        for k, mid in enumerate(res.get("molecules", [])):  # the first one is kept when slides are trimmed
            m = molecules().by_id[mid]
            add(1 if k == 0 else 2, "molecular_structure", f"{_loc(m['name'], lang)} ({m['formula']})", f"molecule:{mid}")
    if cfg.include_equations:
        for k, rid in enumerate(res.get("reactions", [])):
            add(1 if k == 0 else 2, "reaction", _loc(reactions().by_id[rid]["name"], lang), f"reaction:{rid}")
    if res.get("comparison") == "bonds":
        add(1, "comparison", t("compare_bonds", lang), "comparison:bonds")
    elif res.get("comparison") == "reaction_types" and cfg.include_equations:
        add(1, "comparison", t("compare_types", lang), "comparison:reaction_types")
    if cfg.include_examples:
        add(1, "example", t("example", lang), "example")
    add(2, "concept", t("misconception", lang), "concept:misconception")
    if cfg.include_practice:
        add(1, "exercise", t("practice", lang), "exercise")
    if cfg.include_quiz and cfg.quiz_questions:
        per = 1 if cfg.quiz_questions <= 3 else 2
        for i in range(math.ceil(cfg.quiz_questions / per)):
            add(1, "quiz", t("quiz", lang) + (f" {i + 1}" if cfg.quiz_questions > per else ""), f"quiz:{i}:{per}")
    add(0, "summary", t("summary", lang), "summary")
    add(0, "references", t("references", lang), "references")

    # Trim to the requested slide count: drop highest-priority-number items from the end first.
    items = list(cand)

    def drop(pred) -> bool:
        for i in range(len(items) - 1, -1, -1):
            if pred(i):
                items.pop(i)
                return True
        return False

    def repeated(i):  # a later item whose slide type already appears earlier
        return any(items[j][1].type == items[i][1].type for j in range(i))

    for prio in (2, 1):
        # first drop repeats of the same slide type (keeps variety), then the remaining items of this priority
        while len(items) > cfg.slide_count and drop(lambda i: items[i][0] == prio and repeated(i)):
            pass
        while len(items) > cfg.slide_count and drop(lambda i: items[i][0] == prio):
            pass
    title = c["title"]
    objectives = cfg.objectives or [t("explain_obj", lang, t=c["title"]),
                                    *([t("molar_mass_obj", lang, f=c["formula"])] if c.get("formula") else []),
                                    t("visual_obj", lang, t=c["title"]), t("misc_obj", lang)]
    return Outline(title=clip(title, 70)[0], topic_id=tp["id"], language=lang, education_level=cfg.education_level,
                   duration_minutes=cfg.duration_minutes, objectives=[clip(o, 118)[0] for o in objectives[:5]],
                   items=[it for _, it in items])


# ------------------------------------------------------------------ stage 3: scientific validation
def validate_science(slide: Slide) -> list[dict]:
    checks = []
    texts = [slide.title, slide.subtitle or "", slide.body or "", slide.formula or "", *slide.bullet_points]
    if slide.example:
        texts += [slide.example.problem, slide.example.answer, *slide.example.steps]
    if slide.comparison:
        texts += [c for r in slide.comparison.rows for c in r]
    for q in slide.quiz:
        texts += [q.question, *q.options]
    seen = set()
    for txt in texts:
        for tok in re.findall(r"[A-Za-z0-9()]+", txt or ""):
            if tok in seen or not _is_formula(tok):
                continue
            seen.add(tok)
            try:
                engine.molar_mass(re.sub(r"^\d+", "", tok))
                checks.append({"check": "formula", "value": tok, "ok": True})
            except ChemistryError as e:
                checks.append({"check": "formula", "value": tok, "ok": False, "detail": e.message})
    if slide.equation:
        try:
            b = equation.balance(slide.equation)
            ok = bool(b.get("given_coefficients_balanced"))
            checks.append({"check": "equation_balanced", "value": slide.equation, "ok": ok,
                           "detail": None if ok else f"balanced form: {b['balanced_equation']}"})
        except ChemistryError as e:
            checks.append({"check": "equation_balanced", "value": slide.equation, "ok": False, "detail": e.message})
    for q in slide.quiz:
        checks.append({"check": "quiz_key", "value": q.question[:40], "ok": 0 <= q.answer_index < len(q.options)})
    return checks


# ------------------------------------------------------------------ stage 2/4/5
class DeckBuilder:
    def __init__(self, cfg: PresentationConfig, outline: Outline, asset_dir: Path, seed: int | None = None):
        self.cfg, self.outline, self.asset_dir = cfg, outline, asset_dir
        self.lang = cfg.language
        self.tp = knowledge().by_id[outline.topic_id]
        self.c = _loc(self.tp["content"], self.lang)
        self.assets: dict[str, dict] = {}
        self.asset_records: list[dict] = []
        self.seed = seed
        self._quiz: list[dict] | None = None

    # resources
    def atom(self, sym: str) -> str:
        el = elements().by_symbol[sym]
        self.assets[sym] = {"symbol": sym, "name": _loc(el["name"], self.lang), "shells": el["shells"]}
        self.asset_records.append({"asset_type": "atom_diagram", "source_type": "dataset",
                                   "source_reference": f"elements.json:{sym}", "file_path": None})
        return sym

    def molecule(self, mid: str) -> str | None:
        m = molecules().by_id[mid]
        try:
            info = molecule_png(m["smiles"], m["formula"], self.asset_dir / f"{mid}.png")
        except AssetError as e:
            log.warning("molecule asset %s rejected: %s", mid, e)
            return None
        self.assets[mid] = {"id": mid, "name": _loc(m["name"], self.lang), "formula": m["formula"], **info}
        self.asset_records.append({"asset_type": "molecule_2d", "source_type": "rdkit",
                                   "source_reference": f"{m['source']['name']} · SMILES {m['smiles']}",
                                   "file_path": info["path"]})
        return mid

    def quiz_pool(self) -> list[dict]:
        if self._quiz is None:
            calc = 1 if TOPIC_RESOURCES.get(self.tp["id"], {}).get("calc") else 0
            n = max(self.cfg.quiz_questions, 1)
            q = generate_quiz(self.tp["id"], self.cfg.education_level, self.lang, self.cfg.difficulty, n,
                              min(calc, n - 1) if n > 1 else 0, seed=self.seed)
            self._quiz = q["questions"]
            self.quiz_mode = q.get("mode")
        return self._quiz

    # slides
    def build(self) -> tuple[Presentation, list[dict]]:
        slides, report = [], []
        self.slide_items: list[OutlineItem] = []
        for i, it in enumerate(self.outline.items, 1):
            s = self.slide(it, i)
            if s is None:
                continue
            self.slide_items.append(it)
            checks = validate_science(s)
            report.append({"slide_number": len(slides) + 1, "type": s.type, "checks": checks,
                           "ok": all(c["ok"] for c in checks)})
            slides.append(s)
        deck = Presentation(title=self.outline.title, topic_id=self.tp["id"], language=self.lang,
                            education_level=self.cfg.education_level, grade=self.cfg.grade,
                            duration_minutes=self.cfg.duration_minutes, theme=self.cfg.theme,
                            slides=[s.model_dump() for s in slides])
        return deck, report

    def slide(self, it: OutlineItem, n: int) -> Slide | None:
        lang, c, cfg = self.lang, self.c, self.cfg
        focus = it.focus or ""
        base = {"slide_number": n, "type": it.type, "title": it.title}
        ask, misc = c.get("follow_up_question"), c.get("misconception")
        if it.type == "title":
            lvl = cfg.grade or _loc(LEVELS[cfg.education_level], lang)
            return Slide(**base, subtitle=t("subtitle", lang, lvl=lvl),
                         speaker_notes=notes(lang, explain=c["summary"], ask=ask))
        if it.type == "learning_objectives":
            return Slide(**base, bullet_points=self.outline.objectives,
                         speaker_notes=notes(lang, explain=c["summary"]))
        if focus == "concept:summary":
            vis, extra = clip(c["summary"], 300)
            lvl_text = _loc(c["levels"], cfg.education_level) if isinstance(c.get("levels"), dict) else ""
            return Slide(**base, body=vis, bullet_points=sentences(lvl_text, 3),
                         speaker_notes=notes(lang, explain=lvl_text, detail=extra, example=c.get("analogy"), ask=ask))
        if focus == "concept:scientific":
            vis, extra = clip(c["scientific_concept"], 380)
            f = c.get("formula") or None
            has_formula_slide = any(i.type == "formula" for i in self.outline.items)
            return Slide(**base, body=vis, formula=f if f and len(f) <= 80 and not has_formula_slide else None,
                         speaker_notes=notes(lang, explain=c["scientific_concept"], detail=extra,
                                             example=c.get("analogy"), misc=misc))
        if focus == "concept:misconception":
            vis, extra = clip(misc or "", 400)
            if not vis:
                return None
            return Slide(**base, body=vis, speaker_notes=notes(lang, explain=misc, ask=ask, detail=extra))
        if it.type == "formula":
            f = c.get("formula")
            if not f or len(f) > 80:
                return None
            return Slide(**base, formula=f, bullet_points=sentences(c["scientific_concept"], 3),
                         speaker_notes=notes(lang, explain=c["scientific_concept"], example=c.get("example")))
        if focus.startswith("atom:"):
            sym = self.atom(focus.split(":")[1])
            el = elements().by_symbol[sym]
            sh = el["shells"]
            bullets = [f"Z = {el['atomic_number']}", f"{t('shells', lang)}: {'-'.join(map(str, sh))}",
                       f"{t('valence', lang)}: {sh[-1]}", t("model_note", lang)]
            return Slide(**{**base, "type": "diagram"}, bullet_points=bullets, visual={"type": "atom_diagram", "asset_id": sym},
                         speaker_notes=notes(lang, explain=el.get("electron_configuration", ""),
                                             detail=_loc(el.get("chemical_properties") or {}, lang) or None,
                                             misc=t("model_note", lang), source="elements.json (mendeleev / IUPAC)"))
        if focus.startswith("molecule:"):
            mid = self.molecule(focus.split(":")[1])
            if not mid:
                return None
            m = molecules().by_id[mid]
            mm = engine.molar_mass(m["formula"])["molar_mass_g_mol"]
            desc, extra = clip(_loc(m["description"], lang), 260)
            return Slide(**base, formula=m["formula"], body=desc,
                         bullet_points=[f"{t('molar_mass', lang)}: {mm} g/mol"],
                         visual={"type": "molecule_2d", "asset_id": mid},
                         speaker_notes=notes(lang, explain=_loc(m["description"], lang), detail=m.get("structure_note"),
                                             source=f"{m['source']['name']} ({m['source']['license']})", engine=True))
        if focus.startswith("reaction:"):
            r = reactions().by_id[focus.split(":")[1]]
            tname = _loc(T["type_names"][r["type"]], lang)
            expl, extra = clip(_loc(r["explanation"], lang), 220)
            return Slide(**base, equation=r["equation"], body=expl,
                         bullet_points=[f"{t('reaction_type', lang)}: {tname}",
                                        f"{t('conditions', lang)}: {clip(_loc(r['conditions'], lang), 100)[0]}"],
                         visual={"type": "reaction_diagram"},
                         speaker_notes=notes(lang, explain=_loc(r["explanation"], lang), detail=extra,
                                             source="ChemVision curated reaction library", engine=True))
        if focus == "comparison:bonds":
            rows = t("bond_rows", lang)
            return Slide(**base, comparison={"headers": rows[0], "rows": rows[1:]},
                         speaker_notes=notes(lang, explain=c["scientific_concept"], misc=misc))
        if focus == "comparison:reaction_types":
            seen, rows = set(), []
            for r in reactions().reactions:
                if r["type"] not in seen and len(rows) < 6:
                    seen.add(r["type"])
                    rows.append([_loc(T["type_names"][r["type"]], lang), r["equation"].replace("->", "→")])
            return Slide(**base, comparison={"headers": [t("type", lang), t("example_eq", lang)], "rows": rows},
                         speaker_notes=notes(lang, explain=c["scientific_concept"], misc=misc,
                                             source="ChemVision curated reaction library"))
        if it.type == "example":
            ex = self.engine_example()
            if ex:
                return Slide(**base, example=ex, speaker_notes=notes(lang, explain=c.get("example"), engine=True, misc=misc))
            vis, extra = clip(c.get("example") or "", 400)
            if not vis:
                return None
            return Slide(**{**base, "type": "concept"}, body=vis, speaker_notes=notes(lang, explain=c.get("example"), detail=extra))
        if it.type == "exercise":
            items, answers = self.exercises()
            return Slide(**base, bullet_points=items,
                         speaker_notes=notes(lang, answer=" | ".join(answers) if cfg.include_answer_key else None,
                                             ask=ask, engine=True))
        if it.type == "quiz":
            _, idx, per = focus.split(":")
            pool = self.quiz_pool()
            chunk = pool[int(idx) * int(per):(int(idx) + 1) * int(per)]
            if not chunk:
                return None
            qs = [{"question": clip(q["question"], 220)[0], "options": [clip(o, 80)[0] for o in q["options"][:4]],
                   "answer_index": q["answer_index"] if q["answer_index"] < 4 else 0,
                   "explanation": clip(q.get("explanation", ""), 300)[0]} for q in chunk]
            key = " | ".join(f"{i + 1}) {'ABCD'[q['answer_index']]} — {q['explanation']}" for i, q in enumerate(qs))
            return Slide(**base, quiz=qs, speaker_notes=notes(lang, answer=key if cfg.include_answer_key else None,
                                                              misc=misc))
        if it.type == "summary":
            pts = sentences(c["summary"], 2) + sentences(c["scientific_concept"], 2)
            if c.get("formula") and len(c["formula"]) <= 110:
                pts.append(c["formula"])
            return Slide(**base, bullet_points=pts[:5], speaker_notes=notes(lang, ask=ask, misc=misc))
        if it.type == "references":
            refs = list(REFERENCES)
            for a in self.asset_records:
                if a["asset_type"] == "molecule_2d":
                    refs.append({"source_id": "pubchem", "title": "PubChem (NCBI) — molecular structures",
                                 "url": "https://pubchem.ncbi.nlm.nih.gov", "license": "Public domain"})
                    break
            return Slide(**base, references=refs, speaker_notes=notes(lang, explain=knowledge().source_note))
        # concept/diagram/other with a free title: show the scientific concept text
        vis, extra = clip(c["scientific_concept"], 380)
        return Slide(**{**base, "type": "concept"}, body=vis, speaker_notes=notes(lang, detail=extra))

    def engine_example(self):
        res = TOPIC_RESOURCES.get(self.tp["id"], {})
        kind, args = res.get("calc"), res.get("calc_args")
        lang = self.lang
        if kind == "moles":
            f, m = args
            r = engine.moles_from_mass(f, m)
            steps = [step_text(s, lang) for s in r["steps"][:2]]
            problem = t("problem_moles", lang, m=m, f=f)
        elif kind == "concentration":
            f, m, v = args
            r = engine.concentration(v, "mL", formula=f, mass=m, mass_unit="g")
            steps = [step_text(s, lang) for s in r["steps"][:4]]
            problem = t("problem_conc", lang, m=m, f=f, v=v)
        elif kind == "stoichiometry":
            eq, known, m, prod = args
            r = equation.stoichiometry(eq, known, m, "g")
            sp = next(s for s in r["species"] if s["formula"] == prod)
            steps = [step_text(s, lang) for s in r["steps"][:4]]
            problem = t("problem_stoich", lang, eq=eq.replace("->", "→"), p=prod, m=m, r=known)
            r = {"result": {"display": f"{engine.fmt(sp['mass_g'])} g"}}
        else:
            return None
        return {"problem": problem, "steps": [clip(s, 110)[0] for s in steps][:5], "answer": r["result"]["display"],
                "engine_verified": True}

    def exercises(self) -> tuple[list[str], list[str]]:
        lang = self.lang
        res = TOPIC_RESOURCES.get(self.tp["id"], {})
        items, answers = [], []
        mols = res.get("molecules") or ["co2", "nh3"]
        for mid in mols[:2]:
            f = molecules().by_id[mid]["formula"]
            items.append(t("exercise_calc", lang, f=f))
            answers.append(f"{f}: {engine.molar_mass(f)['molar_mass_g_mol']} g/mol")
        f = molecules().by_id[mols[0]]["formula"]
        r = engine.moles_from_mass(f, 10)
        items.append(t("exercise_moles", lang, m=10, f=f))
        answers.append(r["result"]["display"])
        if self.cfg.include_equations:
            for rid in (res.get("reactions") or ["water_synthesis"])[:1]:
                eq = reactions().by_id[rid]["equation"]
                bare = re.sub(r"(^|\s)\d+(?=[A-Z(])", r"\1", eq)
                items.append(t("exercise_balance", lang, eq=bare.replace("->", "→")))
                answers.append(eq.replace("->", "→"))
        q = self.c.get("follow_up_question")
        if q and len(items) < 6:
            items.append(clip(q, 118)[0])
        return items[:6], answers
