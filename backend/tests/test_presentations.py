"""AI Presentation Generator: schema, rendering, PPTX validation, API lifecycle and security."""
import io
import zipfile
from pathlib import Path

import pytest
from pptx import Presentation as OpenPptx
from pydantic import ValidationError

from presentation_service.previews.preview import render_previews, soffice
from presentation_service.renderers.pptx_renderer import render
from presentation_service.renderers.text import segments
from presentation_service.schema import Presentation, Slide
from presentation_service.validators.pptx_validator import validate

from app.schemas.presentation import PresentationConfig
from app.services.presentations.builder import DeckBuilder, plan_outline, validate_science

BASE = "/api/v1/teacher/presentations"


# ---------------------------------------------------------------- schema & text
def test_schema_rejects_invalid_slides():
    with pytest.raises(ValidationError):
        Slide(slide_number=1, type="reaction", title="x")                     # reaction without equation
    with pytest.raises(ValidationError):
        Slide(slide_number=1, type="quiz", title="q", quiz=[{"question": "?", "options": ["a", "b"], "answer_index": 5}])
    with pytest.raises(ValidationError):
        Slide(slide_number=1, type="concept", title="t", bullet_points=["x" * 200])  # overflow-prone bullet
    with pytest.raises(ValidationError):
        Slide(slide_number=1, type="concept", title="t", pptx_code="import os")    # no arbitrary instructions


def test_slide_numbers_are_rewritten():
    d = Presentation(title="T", language="en", education_level="high_school", duration_minutes=45,
                     slides=[{"slide_number": 9, "type": "summary", "title": "a", "bullet_points": ["x"]},
                             {"slide_number": 9, "type": "summary", "title": "b", "bullet_points": ["y"]}])
    assert [s.slide_number for s in d.slides] == [1, 2]


def test_formula_segments():
    assert segments("H2SO4") == [("normal", "H"), ("sub", "2"), ("normal", "SO"), ("sub", "4")]
    assert ("sup", "23") in segments("6.022 × 10^23")
    assert segments("2H2O")[0] == ("normal", "2H")          # coefficient stays normal
    assert segments("Grade 10") == [("normal", "Grade 10")]  # ordinary words untouched
    assert ("sub", "2") in segments("Ca(OH)2")


# ---------------------------------------------------------------- generation pipeline
@pytest.mark.parametrize("lang", ["ko", "vi", "en"])
@pytest.mark.parametrize("theme", ["modern_science", "academic_classroom", "dark_laboratory"])
def test_generated_deck_passes_validation(tmp_path, lang, theme):
    cfg = PresentationConfig(topic="chemical_bonding", language=lang, theme=theme, slide_count=15)
    outline = plan_outline(cfg)
    b = DeckBuilder(cfg, outline, tmp_path / "assets", seed=3)
    deck, science = b.build()
    assert all(r["ok"] for r in science)
    out = tmp_path / "deck.pptx"
    assert render(deck, b.assets, out) == []
    rep = validate(out, len(deck.slides), lang)
    assert rep["ok"], rep["errors"]
    assert rep["stats"]["slides_with_notes"] == len(deck.slides)       # every slide has speaker notes
    assert rep["stats"]["pictures"] >= 1                                # RDKit molecule depiction
    prs = OpenPptx(str(out))
    types = {s.type for s in deck.slides}
    assert {"title", "learning_objectives", "molecular_structure", "reaction", "comparison", "quiz",
            "summary", "references"} <= types
    # editable: real text boxes / tables, not one picture per slide
    for slide in prs.slides:
        assert any(sh.has_text_frame and sh.text_frame.text.strip() for sh in slide.shapes)


def test_outline_respects_slide_count_and_flags():
    cfg = PresentationConfig(topic="stoichiometry", language="en", slide_count=8, include_quiz=False,
                             include_molecular_diagrams=False)
    o = plan_outline(cfg)
    assert len(o.items) <= 8
    assert o.items[0].type == "title" and o.items[-1].type == "references"
    assert not any(i.type in ("quiz", "molecular_structure") for i in o.items)


def test_worked_example_numbers_come_from_engine(tmp_path):
    cfg = PresentationConfig(topic="mole_concept", language="en")
    b = DeckBuilder(cfg, plan_outline(cfg), tmp_path, seed=1)
    deck, _ = b.build()
    ex = next(s for s in deck.slides if s.type == "example").example
    assert ex.engine_verified and ex.answer == "2 mol"   # 36.03 g H2O ÷ 18.015 g/mol


def test_science_validation_catches_bad_content():
    bad = Slide(slide_number=1, type="reaction", title="r", equation="H2 + O2 -> H2O")
    assert not all(c["ok"] for c in validate_science(bad))
    bad2 = Slide(slide_number=1, type="concept", title="Xy2 is a gas", body="Formula Qz3")
    assert all(c["ok"] for c in validate_science(bad2))  # unknown symbols are never treated as formulas
    bad3 = Slide(slide_number=1, type="concept", title="t", body="Fe2O3 + 3CO -> 2Fe + 3CO2")
    assert {c["value"] for c in validate_science(bad3)} >= {"Fe2O3", "3CO2"}


def test_validator_detects_overflow_and_overlap(tmp_path):
    from pptx import Presentation as P
    from pptx.util import Inches, Pt
    prs = P()
    s = prs.slides.add_slide(prs.slide_layouts[6])
    t = s.shapes.add_textbox(Inches(1), Inches(1), Inches(2), Inches(0.5))
    t.name = "title"
    t.text_frame.word_wrap = True
    r = t.text_frame.paragraphs[0].add_run()
    r.text = "This sentence is far too long to fit into a tiny two-inch box at this size " * 3
    r.font.size = Pt(24)
    o = s.shapes.add_textbox(Inches(2), Inches(1.2), Inches(3), Inches(1))
    o.name = "body"
    o.text_frame.text = "x"
    path = tmp_path / "bad.pptx"
    prs.save(path)
    rep = validate(path, 1)
    assert not rep["ok"]
    assert any("overflow" in e for e in rep["errors"])
    assert any("overlaps" in e for e in rep["errors"])


def test_validator_rejects_corrupt_file(tmp_path):
    p = tmp_path / "x.pptx"
    p.write_bytes(b"not a zip")
    assert not validate(p)["ok"]


@pytest.mark.skipif(not soffice(), reason="LibreOffice not installed")
def test_libreoffice_opens_and_previews(tmp_path):
    cfg = PresentationConfig(topic="molar_mass", language="ko", slide_count=6)
    b = DeckBuilder(cfg, plan_outline(cfg), tmp_path, seed=1)
    deck, _ = b.build()
    out = tmp_path / "d.pptx"
    render(deck, b.assets, out)
    r = render_previews(out, tmp_path / "prev")
    assert r["ok"] and r["pages"] == len(deck.slides) and all(Path(i).exists() for i in r["images"])


# ---------------------------------------------------------------- API
def _gen(client, teacher, **kw):
    body = {"topic": "chemical_bonding", "language": "ko", "slide_count": 12, **kw}
    r = client.post(f"{BASE}/generate", json=body, headers=teacher["headers"])
    assert r.status_code == 202, r.text
    p = client.get(f"{BASE}/{r.json()['id']}", headers=teacher["headers"]).json()
    assert p["status"] == "completed", p["job"]
    return p


def test_api_outline_then_generate_with_edited_outline(client, make_user):
    t = make_user("teacher")
    o = client.post(f"{BASE}/outline", json={"topic": "reaction_types", "language": "vi", "slide_count": 10},
                    headers=t["headers"]).json()
    assert len(o["items"]) <= 10
    o["items"] = [i for i in o["items"] if i["type"] != "comparison"]
    o["items"][1]["title"] = "Mục tiêu hôm nay"
    p = _gen(client, t, topic="reaction_types", language="vi", outline=o)
    assert p["slides"][1]["title"] == "Mục tiêu hôm nay"
    assert not any(s["slide_type"] == "comparison" for s in p["slides"])
    assert p["validation"]["ok"] and p["current_version"] == 1


def test_api_download_is_valid_pptx(client, make_user):
    t = make_user("teacher")
    p = _gen(client, t)
    r = client.get(f"{BASE}/{p['id']}/download", headers=t["headers"])
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/vnd.openxmlformats-officedocument.presentationml")
    assert "chemvision_chemical_bonding_ko_" in r.headers["content-disposition"]
    z = zipfile.ZipFile(io.BytesIO(r.content))
    assert "ppt/presentation.xml" in z.namelist()
    assert len(OpenPptx(io.BytesIO(r.content)).slides) == p["slide_count"]


def test_api_access_control(client, make_user):
    owner, other, student = make_user("teacher"), make_user("teacher"), make_user("student")
    p = _gen(client, owner)
    assert client.get(f"{BASE}/{p['id']}", headers=other["headers"]).status_code == 404
    assert client.get(f"{BASE}/{p['id']}/download", headers=other["headers"]).status_code == 404
    assert client.get(f"{BASE}/{p['id']}/download", headers=student["headers"]).status_code == 403
    assert client.get(f"{BASE}/{p['id']}/download").status_code == 401
    assert client.post(f"{BASE}/generate", json={"topic": "molar_mass"}, headers=student["headers"]).status_code == 403


def test_api_slide_editing_preserves_versions(client, make_user):
    t = make_user("teacher")
    p = _gen(client, t, language="en")
    h = t["headers"]
    s2 = p["slides"][1]
    r = client.patch(f"{BASE}/{p['id']}/slides/{s2['id']}", json={"title": "Today's goals"}, headers=h)
    assert r.status_code == 200, r.text
    p2 = client.get(f"{BASE}/{p['id']}", headers=h).json()
    assert p2["current_version"] == 2 and p2["slides"][1]["title"] == "Today's goals"
    v1 = client.get(f"{BASE}/{p['id']}/download?version=1", headers=h)
    assert v1.status_code == 200 and "_v1.pptx" in v1.headers["content-disposition"]   # original preserved
    old_titles = [sh.text_frame.text for sh in OpenPptx(io.BytesIO(v1.content)).slides[1].shapes if sh.name == "title"]
    assert old_titles != ["Today's goals"]

    # an unbalanced equation is refused by the scientific validation stage
    content = {"slide_number": 1, "type": "reaction", "title": "Water", "equation": "H2 + O2 -> H2O"}
    add = client.post(f"{BASE}/{p['id']}/slides", json={"position": 3, "slide": content}, headers=h)
    assert add.status_code == 422                                   # unbalanced equation rejected

    # add, reorder, delete, regenerate one slide, change theme
    new = {"slide_number": 1, "type": "summary", "title": "Extra recap", "bullet_points": ["Ionic vs covalent"]}
    p3 = client.post(f"{BASE}/{p['id']}/slides", json={"position": 3, "slide": new}, headers=h).json()
    assert p3["slides"][2]["title"] == "Extra recap" and p3["slide_count"] == p2["slide_count"] + 1
    ids = [s["id"] for s in p3["slides"]]
    ids[0], ids[-1] = ids[-1], ids[0]
    p4 = client.put(f"{BASE}/{p['id']}/slides/order", json={"slide_ids": ids}, headers=h).json()
    assert p4["slides"][0]["id"] == ids[0]
    p5 = client.delete(f"{BASE}/{p['id']}/slides/{ids[0]}", headers=h).json()
    assert p5["slide_count"] == p3["slide_count"] - 1
    quiz = next(s for s in p5["slides"] if s["slide_type"] == "quiz")
    r = client.post(f"{BASE}/{p['id']}/regenerate-slide", json={"slide_id": quiz["id"]}, headers=h)
    assert r.status_code == 200, r.text
    p6 = client.patch(f"{BASE}/{p['id']}", json={"theme": "dark_laboratory"}, headers=h).json()
    full = client.get(f"{BASE}/{p['id']}", headers=h).json()
    assert full["theme"] == "dark_laboratory" and full["validation"]["ok"]
    assert len(full["versions"]) == full["current_version"] >= 7, [full["job"], full["versions"]]
    del p6


def test_api_regenerate_and_list(client, make_user):
    t = make_user("teacher")
    p = _gen(client, t, topic="molar_mass", language="en")
    r = client.post(f"{BASE}/{p['id']}/regenerate", headers=t["headers"])
    assert r.status_code == 200
    full = client.get(f"{BASE}/{p['id']}", headers=t["headers"]).json()
    assert full["current_version"] == 2 and full["status"] == "completed"
    lst = client.get(BASE, headers=t["headers"]).json()
    assert [x["id"] for x in lst] == [p["id"]]


def test_api_unknown_topic(client, make_user):
    t = make_user("teacher")
    r = client.post(f"{BASE}/outline", json={"topic": "quantum gravity"}, headers=t["headers"])
    assert r.status_code == 422
