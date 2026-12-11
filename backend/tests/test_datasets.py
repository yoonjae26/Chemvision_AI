"""Validation of curated scientific/educational datasets."""
import random

from app.repositories.datasets import elements, knowledge, molecules
from app.schemas.ai import SIMULATIONS
from app.services.ai.generators import calculation_question
from app.services.chemistry import engine


def test_118_elements_with_three_names():
    els = elements().elements
    assert [e["atomic_number"] for e in els] == list(range(1, 119))
    for e in els:
        assert all(e["name"][k].strip() for k in ("ko", "vi", "en")), e["symbol"]
        assert sum(e["shells"]) == e["atomic_number"]
        assert e["atomic_mass"] > 0 and e["period"] in range(1, 8)
    o = elements().by_symbol["O"]
    assert o["name"] == {"en": "Oxygen", "ko": "산소", "vi": o["name"]["vi"]} and o["atomic_mass"] == 15.999


def test_search_by_name_symbol_number():
    s = elements().search
    assert s("8")[0]["symbol"] == "O"
    assert s("Fe")[0]["symbol"] == "Fe"
    assert s("oxygen")[0]["symbol"] == "O"
    assert s("산소")[0]["symbol"] == "O"
    assert any(e["symbol"] == "Na" for e in s("natri"))


def test_molecule_library():
    ms = molecules().molecules
    required = {"H2O", "CO2", "O2", "N2", "H2", "NH3", "CH4", "C2H5OH", "C6H12O6", "HCl", "NaCl", "H2SO4", "CH3COOH"}
    assert required <= {m["formula"] for m in ms}
    for m in ms:
        # atoms in the 3D structure must match the formula exactly
        counts = {}
        for a in m["atoms"]:
            counts[a["element"]] = counts.get(a["element"], 0) + 1
        assert counts == dict(engine.parse_formula(m["formula"]).elements), m["id"]
        assert m["source"]["name"] and m["structure_type"]
        assert all(0 <= b["a"] < len(m["atoms"]) and 0 <= b["b"] < len(m["atoms"]) for b in m["bonds"])


def test_knowledge_base_complete():
    kb = knowledge()
    assert len(kb.topics) >= 10
    for t in kb.topics:
        assert t.get("simulation") in SIMULATIONS or t.get("simulation") is None
        for lang in ("en", "ko", "vi"):
            c = t["content"][lang]
            assert c["title"] and c["summary"] and c["scientific_concept"]
            assert set(c["levels"]) == {"middle_school", "high_school", "university"}
        assert all(r in kb.by_id for r in t.get("related_topics", []))


def test_question_bank_valid():
    for q in knowledge().questions:
        assert q["topic"] in knowledge().by_id
        for lang in ("en", "ko", "vi"):
            assert len(q["options"][lang]) == 4 and q["question"][lang]
        assert 0 <= q["answer_index"] < 4


def test_engine_generated_questions_are_correct():
    rng = random.Random(42)
    for lang in ("en", "ko", "vi"):
        for _ in range(40):
            q = calculation_question(lang, rng)
            assert len(q.options) == 4 and len(set(q.options)) == 4
            assert 0 <= q.answer_index < 4
