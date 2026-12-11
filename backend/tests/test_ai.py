"""AI layer tests (offline mode + validation/fallback behaviour with a fake LLM)."""
import json

import pytest

from app.schemas.ai import LessonContent, TutorAnswer
from app.services.ai import nlp, providers, tutor
from app.services.ai.generators import generate_lesson, generate_quiz


@pytest.mark.parametrize("text,lang", [("몰이 뭐예요?", "ko"), ("Mol là gì?", "vi"), ("What is a mole?", "en")])
def test_language_detection(text, lang):
    assert nlp.detect_language(text) == lang


@pytest.mark.parametrize("text,intent", [
    ("How many moles are in 36 g of H2O?", "numerical_calculation"),
    ("H2O 36 g은 몇 몰인가요?", "numerical_calculation"),
    ("Có bao nhiêu mol trong 36 g nước?", "numerical_calculation"),
    ("Balance Fe + O2 -> Fe2O3", "reaction_question"),
    ("Cân bằng phương trình Fe + O2 -> Fe2O3", "reaction_question"),
    ("Explain the mole concept", "concept_explanation"),
    ("Tell me about NH3", "molecular_question"),
    ("Give me a practice question about moles", "practice_question"),
])
def test_intent(text, intent):
    assert nlp.analyze(text).intent == intent


def test_does_not_read_words_as_formulas():
    assert nlp.extract_formulas("How In I Can") == []


@pytest.mark.parametrize("lang", ["en", "ko", "vi"])
def test_offline_tutor_uses_engine(lang):
    r = tutor.answer("How many moles are in 36 g of H2O?", lang, "high_school", force_offline=True)
    assert r["calculation"]["moles"] == pytest.approx(1.998, abs=1e-3)
    assert "1.998" in r["answer"]
    assert any(s["type"] == "chemistry_engine" for s in r["sources"])


def test_offline_tutor_reports_uncertainty():
    r = tutor.answer("What is the meaning of life?", "en", "high_school", force_offline=True)
    assert r["structured"]["uncertainty"]


def test_level_adaptation():
    ms = tutor.answer("Explain the mole concept", "en", "middle_school", force_offline=True)["structured"]
    uni = tutor.answer("Explain the mole concept", "en", "university", force_offline=True)["structured"]
    assert ms["scientific_concept"] != uni["scientific_concept"]


class FakeProvider:
    name = "fake"

    def __init__(self, outputs):
        self.outputs = list(outputs)
        self.calls = 0

    def complete_json(self, system, messages):
        self.calls += 1
        return providers.LLMResult(self.outputs.pop(0), "fake-model", 10, 5)


def test_invalid_llm_output_is_repaired_then_accepted():
    good = json.dumps({"short_explanation": "ok", "steps": []})
    p = FakeProvider(["not json at all", good])
    obj, _ = providers.call_validated(p, "sys", [{"role": "user", "content": "q"}], TutorAnswer)
    assert obj.short_explanation == "ok" and p.calls == 2


def test_invalid_llm_output_falls_back_to_offline(monkeypatch):
    p = FakeProvider(["{}", "{\"wrong\": 1}"])
    monkeypatch.setattr(tutor, "get_provider", lambda: p)
    r = tutor.answer("How many moles are in 18 g of H2O?", "en", "high_school")
    assert r["mode"] == "offline" and "llm_unavailable" in r["validation_issues"]
    assert r["calculation"]["moles"] == pytest.approx(0.9992, abs=1e-4)


def test_llm_answer_contradicting_engine_is_flagged(monkeypatch):
    bad = json.dumps({"short_explanation": "It is 2.5 mol.", "steps": ["36/18 = 2.5"]})
    monkeypatch.setattr(tutor, "get_provider", lambda: FakeProvider([bad]))
    r = tutor.answer("How many moles are in 36 g of H2O?", "en", "high_school")
    assert r["mode"] == "llm" and "engine_result_not_quoted" in r["validation_issues"]
    assert r["calculation"]["result"]["display"] == "1.998 mol"  # engine card stays authoritative


def test_lesson_schema_strips_invented_simulations():
    c = LessonContent(lesson_title="x", learning_objectives=["a"],
                      visualizations=[{"simulation": "mole_simulation"}, {"simulation": "vr_lab_9000"}])
    assert [v.simulation for v in c.visualizations] == ["mole_simulation"]


@pytest.mark.parametrize("lang", ["en", "ko", "vi"])
def test_offline_lesson_and_quiz(lang, monkeypatch):
    monkeypatch.setattr("app.services.ai.generators.get_provider", lambda: None)
    les = generate_lesson("mole_concept", "high_school", lang, 45, [])
    assert les["content"].lesson_title and les["content"].assessment_questions
    assert sum(a.duration_minutes for a in les["content"].interactive_activities) == 45
    q = generate_quiz("mole_concept", "high_school", lang, "mixed", 6, 2, seed=1)
    assert len(q["questions"]) == 6 and sum(x["kind"] == "calculation" for x in q["questions"]) == 2


def test_unicode_subscripts_are_parsed():
    from app.services.ai import tutor
    r = tutor.answer("Calculate the molar mass of H₂SO₄", "en", "high_school", force_offline=True)
    assert r["calculation"]["molar_mass_g_mol"] == pytest.approx(98.07, abs=0.01)


def test_equation_in_parentheses_and_stoichiometry_result():
    from app.services.ai import tutor
    r = tutor.answer("What mass of water forms from 4.032 g of H₂ with excess O₂ (2H₂ + O₂ → 2H₂O)?",
                     "en", "high_school", force_offline=True)
    assert r["calculation"]["calculation_type"] == "stoichiometry"
    assert "36.03 g" in r["answer"]


def test_ph_question_is_not_answered_with_unrelated_quantity():
    from app.services.ai import tutor
    r = tutor.answer("What is the pH of 0.010 mol/L HCl?", "en", "high_school", force_offline=True)
    assert not r.get("calculation")
