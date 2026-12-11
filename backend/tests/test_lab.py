"""Virtual lab: rule engine + quantities + API."""
import pytest

from app.services.chemistry import lab
from app.services.chemistry.errors import ChemistryError


def kinds(r):
    return [o["kind"] for o in r["observations"]]


@pytest.mark.parametrize("a,b,ppt", [("AgNO3", "NaCl", "AgCl"), ("BaCl2", "Na2SO4", "BaSO4"), ("CuSO4", "NaOH", "Cu(OH)2"),
                                     ("FeCl3", "NaOH", "Fe(OH)3"), ("Pb(NO3)2", "KI", "PbI2"), ("Ca(OH)2", "Na2CO3", "CaCO3"),
                                     ("AgNO3", "K2CrO4", "Ag2CrO4")])
def test_precipitates(a, b, ppt):
    r = lab.mix(a, b)
    assert r["reaction"] and "precipitation" in r["types"]
    assert any(o["kind"] == "precipitate" and o["formula"] == ppt for o in r["observations"])
    assert r["equation"] and "->" in r["equation"]


@pytest.mark.parametrize("a,b,gas", [("Na2CO3", "HCl", "CO2"), ("CaCO3", "HCl", "CO2"), ("Zn", "HCl", "H2"),
                                     ("Mg", "H2SO4", "H2"), ("NH4Cl", "NaOH", "NH3"), ("Na2S", "HCl", "H2S"), ("Cu", "HNO3", "NO")])
def test_gases(a, b, gas):
    r = lab.mix(a, b)
    assert r["reaction"] and any(o["kind"] == "gas" and o["formula"] == gas for o in r["observations"])


@pytest.mark.parametrize("a,b", [("NaCl", "KBr"), ("Cu", "HCl"), ("Ag", "H2SO4"), ("Cu", "ZnSO4"), ("CaCO3", "NaOH"), ("NaCl", "NaCl")])
def test_no_reaction(a, b):
    r = lab.mix(a, b)
    assert not r["reaction"] and r["equation"] is None and r["explanation"]


def test_unsupported_is_not_guessed():
    for a, b in [("FeCl3", "KI"), ("AlCl3", "Na2CO3"), ("Al", "NaOH")]:
        r = lab.mix(a, b)
        assert r["types"] == ["unsupported"] and not r["reaction"] and r["equation"] is None


def test_displacement_and_colour():
    r = lab.mix("Fe", "CuSO4", "vi")
    assert r["equation"] == "Fe + CuSO4 -> FeSO4 + Cu" and "deposit" in kinds(r)
    assert lab.mix("Cu", "AgNO3")["equation"] == "Cu + 2AgNO3 -> Cu(NO3)2 + 2Ag"


def test_quantities_limiting_and_mass():
    r = lab.mix("AgNO3", "NaCl", "en", {"a": {"volume_ml": 20, "concentration": 0.1}, "b": {"volume_ml": 10, "concentration": 0.1}})
    q = r["quantities"]
    assert q["limiting"] == "NaCl" and q["total_volume_ml"] == 30
    agcl = next(p for p in q["products"] if p["formula"] == "AgCl")
    assert agcl["state"] == "solid" and abs(agcl["mass_g"] - 0.1433) < 1e-3
    assert q["excess"][0]["formula"] == "AgNO3" and abs(q["excess"][0]["moles"] - 0.001) < 1e-9


def test_quantities_gas_volume_and_leftover_solid():
    q = lab.mix("CaCO3", "HCl", "en", {"a": {"mass_g": 2}, "b": {"volume_ml": 20, "concentration": 1}})["quantities"]
    co2 = next(p for p in q["products"] if p["formula"] == "CO2")
    assert q["limiting"] == "HCl" and abs(co2["volume_ml"] - 247.9) < 0.1
    assert q["excess"][0]["formula"] == "CaCO3"


def test_ph_after_neutralisation():
    q = lab.mix("HCl", "NaOH", "en", {"a": {"volume_ml": 25, "concentration": 0.1}, "b": {"volume_ml": 20, "concentration": 0.1}})["quantities"]
    assert abs(q["ph"] - 1.95) < 0.01
    q = lab.mix("HCl", "NaOH", "en", {"a": {"volume_ml": 10, "concentration": 0.1}, "b": {"volume_ml": 10, "concentration": 0.1}})["quantities"]
    assert q["ph"] == 7.0 and q["limiting"] is None
    q = lab.mix("H2SO4", "NaOH", "en", {"a": {"volume_ml": 10, "concentration": 0.1}, "b": {"volume_ml": 30, "concentration": 0.1}})["quantities"]
    assert abs(q["ph"] - (14 + __import__("math").log10(0.001 / 0.04))) < 0.01


def test_amount_validation():
    with pytest.raises(ChemistryError):
        lab.mix("HCl", "NaOH", "en", {"a": {"volume_ml": 5000, "concentration": 0.1}})
    with pytest.raises(ChemistryError):
        lab.mix("XYZ", "NaOH")


def test_languages():
    for lang in ("ko", "vi", "en"):
        r = lab.mix("AgNO3", "NaCl", lang)
        assert r["observations"][0]["text"] and r["quantities"]["steps"]
    assert "흰색" in lab.mix("AgNO3", "NaCl", "ko")["observations"][0]["text"]


def test_api(client):
    r = client.get("/api/v1/chemistry/lab/substances?language=vi")
    assert r.status_code == 200 and len(r.json()["substances"]) > 30 and r.json()["suggested"]
    r = client.post("/api/v1/chemistry/lab/mix", json={"a": "CuSO4", "b": "NaOH", "language": "ko",
                                                       "amount_a": {"volume_ml": 10, "concentration": 0.5},
                                                       "amount_b": {"volume_ml": 10, "concentration": 1.0}})
    assert r.status_code == 200 and r.json()["quantities"]["limiting"] is None
    assert client.post("/api/v1/chemistry/lab/mix", json={"a": "Q", "b": "NaOH"}).status_code in (400, 422)
