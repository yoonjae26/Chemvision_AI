"""Reference tests for the deterministic Chemistry Engine (PRD §26 Chemistry Engine)."""
import pytest

from app.repositories.datasets import reactions
from app.services.chemistry import engine, equation
from app.services.chemistry.errors import ChemistryError
from app.services.chemistry.formula import parse_formula

# Reference molar masses computed from IUPAC conventional atomic weights.
REFERENCE_MOLAR_MASS = {
    "H2O": 18.015, "CO2": 44.009, "O2": 31.998, "N2": 28.014, "H2": 2.016, "NH3": 17.031, "CH4": 16.043,
    "C2H5OH": 46.069, "C6H12O6": 180.156, "HCl": 36.458, "NaCl": 58.44, "H2SO4": 98.072, "CH3COOH": 60.052,
    "Ca(OH)2": 74.092, "Al2(SO4)3": 342.132, "CuSO4·5H2O": 249.677, "K4[Fe(CN)6]": 368.345, "NaOH": 39.997,
    "CaCO3": 100.086, "Fe2O3": 159.687,
}


@pytest.mark.parametrize("formula,expected", REFERENCE_MOLAR_MASS.items())
def test_molar_mass_reference(formula, expected):
    assert engine.molar_mass(formula)["molar_mass_g_mol"] == pytest.approx(expected, abs=0.0015)


@pytest.mark.parametrize("formula,counts", [
    ("H2O", {"H": 2, "O": 1}),
    ("Ca(OH)2", {"Ca": 1, "O": 2, "H": 2}),
    ("Al2(SO4)3", {"Al": 2, "S": 3, "O": 12}),
    ("CuSO4·5H2O", {"Cu": 1, "S": 1, "O": 9, "H": 10}),
    ("K4[Fe(CN)6]", {"K": 4, "Fe": 1, "C": 6, "N": 6}),
    ("C₆H₁₂O₆", {"C": 6, "H": 12, "O": 6}),
    ("CH3COOH", {"C": 2, "H": 4, "O": 2}),
    ("Co", {"Co": 1}),
    ("CO", {"C": 1, "O": 1}),
])
def test_parser(formula, counts):
    assert dict(parse_formula(formula).elements) == counts


def test_parser_structured_output():
    assert parse_formula("H2O").to_dict()["elements"] == {"H": 2, "O": 1}


@pytest.mark.parametrize("bad,code", [
    ("", "empty_formula"), ("h2o", "lowercase_symbol"), ("Xx", "unknown_element"), ("Ca(OH", "unbalanced_parentheses"),
    ("CaOH)2", "unbalanced_parentheses"), ("H0", "zero_count"), ("SO4^2-", "charges_not_supported"),
    ("H2O!", "invalid_character"), ("()", "empty_group"), ("Hx", "unknown_element"),
])
def test_parser_rejects(bad, code):
    with pytest.raises(ChemistryError) as e:
        parse_formula(bad)
    assert e.value.code == code


def test_moles_from_mass_matches_spec_example():
    r = engine.moles_from_mass("H2O", 18)
    assert r["molar_mass_g_mol"] == 18.015
    assert r["moles"] == pytest.approx(0.9992, abs=1e-4)
    assert r["steps"] and r["formula_used"] == "n = m / M" and r["rounding_policy"]


def test_units_are_converted():
    assert engine.moles_from_mass("H2O", 18015, "mg")["moles"] == pytest.approx(1.0, rel=1e-6)
    assert engine.mass_from_moles("NaCl", 500, "mmol")["mass_g"] == pytest.approx(29.22, rel=1e-4)
    assert engine.mass_from_moles("NaCl", 1, "mol", "kg")["mass"] == pytest.approx(0.05844, rel=1e-4)
    # liters vs milliliters must be distinguished
    a = engine.concentration(250, "mL", moles=0.1)["concentration_mol_l"]
    b = engine.concentration(0.25, "L", moles=0.1)["concentration_mol_l"]
    assert a == b == pytest.approx(0.4)


def test_particles():
    assert engine.particles_from_moles(1)["particles"] == pytest.approx(6.022e23, rel=1e-3)
    r = engine.particles_from_moles(2, formula="H2O")
    assert r["atoms"]["H"] == pytest.approx(2 * 2 * 6.02214076e23, rel=1e-3)
    assert engine.moles_from_particles(3.011e23)["moles"] == pytest.approx(0.5, rel=1e-3)


def test_concentration_from_mass():
    assert engine.concentration(1, "L", formula="NaCl", mass=58.44)["concentration_mol_l"] == pytest.approx(1.0, rel=1e-4)


@pytest.mark.parametrize("bad", [0, -1, "abc", float("inf")])
def test_invalid_numbers(bad):
    with pytest.raises(ChemistryError):
        engine.moles_from_mass("H2O", bad)


def test_unknown_unit():
    with pytest.raises(ChemistryError) as e:
        engine.moles_from_mass("H2O", 1, "lb")
    assert e.value.code == "unsupported_unit"


def test_deterministic():
    assert engine.moles_from_mass("C6H12O6", 90) == engine.moles_from_mass("C6H12O6", 90)


def test_fmt_scientific_notation():
    assert engine.fmt(engine.Decimal("6.02214076e23")) == "6.022 × 10^23"
    assert engine.fmt(engine.Decimal("0.5")) == "0.5"


# ---------------- equations ----------------

@pytest.mark.parametrize("eq,expected", [
    ("H2 + O2 -> H2O", "2H2 + O2 -> 2H2O"),
    ("Fe + O2 -> Fe2O3", "4Fe + 3O2 -> 2Fe2O3"),
    ("C3H8 + O2 -> CO2 + H2O", "C3H8 + 5O2 -> 3CO2 + 4H2O"),
    ("KMnO4 + HCl -> KCl + MnCl2 + H2O + Cl2", "2KMnO4 + 16HCl -> 2KCl + 2MnCl2 + 8H2O + 5Cl2"),
    ("Al + CuSO4 → Al2(SO4)3 + Cu", "2Al + 3CuSO4 -> Al2(SO4)3 + 3Cu"),
    ("C6H12O6 + O2 = CO2 + H2O", "C6H12O6 + 6O2 -> 6CO2 + 6H2O"),
    ("NaOH(aq) + HCl(aq) -> NaCl(aq) + H2O(l)", "NaOH + HCl -> NaCl + H2O"),
])
def test_balance(eq, expected):
    assert equation.balance(eq)["balanced_equation"] == expected


def test_every_library_reaction_is_balanced_as_listed():
    for r in reactions().reactions:
        b = equation.balance(r["equation"])
        assert b["given_coefficients_balanced"] is True, r["id"]
        assert b["classification"]["type"] == r["type"], r["id"]
        assert all(x["left"] == x["right"] for x in b["atom_balance"])


def test_balance_reports_feasibility_limits():
    b = equation.balance("Fe + O2 -> Fe2O3")
    assert b["validity"]["mathematically_balanced"] and not b["validity"]["chemically_verified"]
    assert "does not prove" in b["validity"]["note"]


@pytest.mark.parametrize("bad,code", [
    ("H2 + O2", "missing_arrow"), ("H2 -> O2", "element_mismatch"), ("H2 + -> H2O", "empty_species"),
    ("H2O -> H2O -> H2O", "multiple_arrows"),
])
def test_balance_errors(bad, code):
    with pytest.raises(ChemistryError) as e:
        equation.balance(bad)
    assert e.value.code == code


def test_classification_heuristics():
    assert equation.balance("Zn + CuSO4 -> ZnSO4 + Cu")["classification"]["type"] == "single_displacement"
    assert equation.balance("KOH + HNO3 -> KNO3 + H2O")["classification"]["type"] == "neutralization"
    assert equation.balance("Pb(NO3)2 + KI -> PbI2 + KNO3")["classification"]["type"] == "double_displacement"


def test_stoichiometry_and_limiting():
    s = equation.stoichiometry("CH4 + O2 -> CO2 + H2O", "CH4", 16.043, "g")
    by = {x["formula"]: x for x in s["species"]}
    assert by["O2"]["moles"] == pytest.approx(2.0, rel=1e-4)
    assert by["H2O"]["mass_g"] == pytest.approx(36.03, rel=1e-3)
    lim = equation.limiting_reagent("H2 + O2 -> H2O", {"H2": 4, "O2": 16})
    assert lim["limiting_reagent"] == "O2"
    assert lim["theoretical_yield"][0]["mass_g"] == pytest.approx(18.01, rel=1e-3)


def test_mass_conservation_property():
    """Sum of reactant masses equals sum of product masses for balanced equations."""
    for r in reactions().reactions:
        b = equation.balance(r["equation"])
        left = sum(x["coefficient"] * engine.molar_mass(x["formula"])["molar_mass_g_mol"] for x in b["reactants"])
        right = sum(x["coefficient"] * engine.molar_mass(x["formula"])["molar_mass_g_mol"] for x in b["products"])
        assert left == pytest.approx(right, abs=0.01), r["id"]
