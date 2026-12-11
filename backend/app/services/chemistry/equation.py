"""Chemical equation parsing, conservation checks, balancing and stoichiometry.

Balancing is linear algebra: build the element × species composition matrix
(products negated) and find its integer null space with SymPy (exact rationals).
A unique, all-positive solution means the equation can be balanced; anything else
is reported as an error rather than guessed.

IMPORTANT: a mathematically balanced equation is not proof that the reaction is
chemically valid or feasible under given conditions. Responses carry that note.
"""
import re
from decimal import Decimal
from functools import reduce
from math import gcd

import sympy

from app.repositories.datasets import reactions
from app.services.chemistry.engine import (AMOUNT_UNITS, MASS_UNITS, ROUNDING_POLICY, _num, _positive, _step,
                                            _unit, fmt, molar_mass_exact)
from app.services.chemistry.errors import ChemistryError
from app.services.chemistry.formula import normalize, parse_formula

ARROWS = ["<=>", "<->", "->", "=>", "→", "⟶", "⇌", "="]
STATE_RE = re.compile(r"\((s|l|g|aq)\)$")
FEASIBILITY_NOTE = ("A mathematically balanced equation shows conservation of atoms only. It does not prove that "
                    "the reaction occurs, or occurs under every condition.")


def _split_side(side: str) -> list[tuple[int | None, str]]:
    species = []
    for raw in side.split("+"):
        tok = normalize(raw)
        if not tok:
            raise ChemistryError("empty_species", "Empty species in equation (check '+' signs).")
        tok = STATE_RE.sub("", tok)
        m = re.match(r"^(\d+)(?=[A-Z(\[])", tok)
        coef = int(m.group(1)) if m else None
        formula = tok[m.end():] if m else tok
        if coef == 0:
            raise ChemistryError("zero_count", "Coefficients must be at least 1.")
        species.append((coef, formula))
    return species


def parse_equation(text: str) -> dict:
    if not text or not text.strip():
        raise ChemistryError("empty_equation", "Equation is empty.")
    if len(text) > 300:
        raise ChemistryError("equation_too_long", "Equation is too long.")
    arrow = next((a for a in ARROWS if a in text), None)
    if not arrow:
        raise ChemistryError("missing_arrow", "Equation needs an arrow, e.g. H2 + O2 -> H2O.")
    left, _, right = text.partition(arrow)
    if any(a in right for a in ARROWS):
        raise ChemistryError("multiple_arrows", "Equation must contain exactly one arrow.")
    react, prod = _split_side(left), _split_side(right)
    out = {"reactants": [], "products": []}
    for side, items in (("reactants", react), ("products", prod)):
        for coef, f in items:
            parsed = parse_formula(f)
            out[side].append({"formula": parsed.formula, "elements": dict(parsed.elements), "given_coefficient": coef})
    return out


def _count(side: list[dict], coefs: list[int]) -> dict[str, int]:
    tot: dict[str, int] = {}
    for sp, c in zip(side, coefs):
        for el, n in sp["elements"].items():
            tot[el] = tot.get(el, 0) + n * c
    return tot


def _format(side: list[dict], coefs: list[int]) -> str:
    return " + ".join(f"{c if c != 1 else ''}{sp['formula']}" for sp, c in zip(side, coefs))


def classify(react: list[dict], prod: list[dict]) -> dict:
    """Heuristic classification for the six supported textbook categories."""
    rf = [s["formula"] for s in react]
    pf = [s["formula"] for s in prod]
    is_element = lambda s: len(s["elements"]) == 1  # noqa: E731
    if "O2" in rf and "CO2" in pf and "H2O" in pf and all(set(s["elements"]) <= {"C", "H", "O"} for s in react):
        t = "combustion"
    elif "H2O" in pf and any(f.startswith("H") and f not in ("H2O", "H2O2", "H2") for f in rf) \
            and any("OH" in f and not f.startswith("H") and "COOH" not in f for f in rf):
        t = "neutralization"
    elif len(react) >= 2 and len(prod) == 1:
        t = "synthesis"
    elif len(react) == 1 and len(prod) >= 2:
        t = "decomposition"
    elif len(react) == 2 and len(prod) == 2 and sum(map(is_element, react)) == 1 and sum(map(is_element, prod)) == 1:
        t = "single_displacement"
    elif len(react) == 2 and len(prod) == 2 and not any(map(is_element, react + prod)):
        t = "double_displacement"
    else:
        t = "unclassified"
    return {"type": t, "method": "heuristic"}


def _library_match(react: list[dict], prod: list[dict]) -> dict | None:
    key = (sorted(s["formula"] for s in react), sorted(s["formula"] for s in prod))
    for r in reactions().reactions:
        p = parse_equation(r["equation"])
        if (sorted(s["formula"] for s in p["reactants"]), sorted(s["formula"] for s in p["products"])) == key:
            return r
    return None


def balance(text: str) -> dict:
    eq = parse_equation(text)
    react, prod = eq["reactants"], eq["products"]
    species = react + prod
    elements_all = sorted({el for s in species for el in s["elements"]})
    left_el = {el for s in react for el in s["elements"]}
    right_el = {el for s in prod for el in s["elements"]}
    if left_el != right_el:
        missing = sorted(left_el ^ right_el)
        raise ChemistryError("element_mismatch",
                             f"Elements {missing} appear on only one side, so atoms cannot be conserved.",
                             elements=missing)
    matrix = sympy.Matrix([[s["elements"].get(el, 0) * (1 if i < len(react) else -1)
                            for i, s in enumerate(species)] for el in elements_all])
    null = matrix.nullspace()
    if len(null) != 1:
        raise ChemistryError("not_uniquely_balanceable",
                             "This equation has no unique balanced form (it may combine independent reactions "
                             "or be impossible).", dimension=len(null))
    vec = null[0]
    lcm = reduce(sympy.ilcm, [sympy.fraction(x)[1] for x in vec], 1)
    ints = [int(x * lcm) for x in vec]
    if all(v <= 0 for v in ints):
        ints = [-v for v in ints]
    if any(v <= 0 for v in ints):
        raise ChemistryError("not_balanceable", "No balanced form with all-positive coefficients exists.")
    g = reduce(gcd, ints)
    coefs = [v // g for v in ints]
    rc, pc = coefs[:len(react)], coefs[len(react):]

    given = [s["given_coefficient"] for s in species]
    gc = [c or 1 for c in given]  # an omitted coefficient means 1
    given_balanced = _count(react, gc[:len(react)]) == _count(prod, gc[len(react):])

    left_counts, right_counts = _count(react, rc), _count(prod, pc)
    lib = _library_match(react, prod)
    classification = ({"type": lib["type"], "method": "verified_library", "reaction_id": lib["id"]}
                      if lib else classify(react, prod))
    balanced_eq = f"{_format(react, rc)} -> {_format(prod, pc)}"
    steps = [
        {"key": "step.eq_parse", "description": "Identify reactants and products",
         "expression": f"{' + '.join(s['formula'] for s in react)} → {' + '.join(s['formula'] for s in prod)}"},
        {"key": "step.eq_elements", "description": "List each element and count its atoms on both sides",
         "expression": ", ".join(elements_all)},
        {"key": "step.eq_solve", "description": "Find the smallest whole-number coefficients that make every element count equal",
         "expression": balanced_eq},
        {"key": "step.eq_check", "description": "Check conservation of atoms",
         "expression": "; ".join(f"{el}: {left_counts[el]} = {right_counts[el]}" for el in elements_all)},
    ]
    return {
        "input": text, "balanced_equation": balanced_eq,
        "reactants": [{"formula": s["formula"], "coefficient": c} for s, c in zip(react, rc)],
        "products": [{"formula": s["formula"], "coefficient": c} for s, c in zip(prod, pc)],
        "atom_balance": [{"element": el, "left": left_counts[el], "right": right_counts[el]} for el in elements_all],
        "given_coefficients_balanced": given_balanced,
        "classification": classification,
        "library_reaction": lib,
        "validity": {
            "mathematically_balanced": True,
            "chemically_verified": bool(lib),
            "verification_source": "ChemVision curated reaction library" if lib else None,
            "note": FEASIBILITY_NOTE,
        },
        "steps": steps,
    }


def stoichiometry(equation: str, known_formula: str, amount: float, unit: str = "g") -> dict:
    """Given an amount of one species, compute moles and mass of every other species
    from mole ratios of the balanced equation. Also supports multiple reactants via
    `limiting_reagent`."""
    bal = balance(equation)
    allsp = [(s["formula"], s["coefficient"], "reactant") for s in bal["reactants"]] + \
            [(s["formula"], s["coefficient"], "product") for s in bal["products"]]
    known = normalize(known_formula)
    match = [s for s in allsp if s[0] == known]
    if not match:
        raise ChemistryError("species_not_in_equation", f"{known} is not in the equation.", formula=known)
    kf, kc, _ = match[0]
    a = _positive(amount, "amount")
    steps = []
    if unit in MASS_UNITS:
        g = a * MASS_UNITS[unit]
        Mk = molar_mass_exact(parse_formula(kf))
        n_known = g / Mk
        steps.append(_step("step.divide_mass", f"Moles of {kf}: n = m / M",
                           f"n({kf}) = {fmt(g, 6)} g ÷ {round(Mk, 3)} g/mol = {fmt(n_known)} mol", n_known, "mol"))
    else:
        n_known = a * _unit(unit, AMOUNT_UNITS, "amount")
    results = []
    for f, c, role in allsp:
        n = n_known * Decimal(c) / Decimal(kc)
        M = molar_mass_exact(parse_formula(f))
        if f != kf:
            steps.append(_step("step.mole_ratio", f"Mole ratio {kf} : {f} = {kc} : {c}",
                               f"n({f}) = {fmt(n_known)} × {c}/{kc} = {fmt(n)} mol", n, "mol"))
        results.append({"formula": f, "role": role, "coefficient": c, "moles": _num(n),
                        "molar_mass_g_mol": float(round(M, 3)), "mass_g": _num(n * M)})
    return {"balanced_equation": bal["balanced_equation"], "known": {"formula": kf, "amount": float(a), "unit": unit},
            "species": results, "steps": steps, "formula_used": "n(B) = n(A) × ν(B) / ν(A)",
            "rounding_policy": ROUNDING_POLICY, "validity": bal["validity"]}


def limiting_reagent(equation: str, amounts: dict[str, float], unit: str = "g") -> dict:
    """amounts: reactant formula -> amount (in `unit`). Returns limiting reagent and theoretical yields."""
    bal = balance(equation)
    react = {s["formula"]: s["coefficient"] for s in bal["reactants"]}
    if not amounts:
        raise ChemistryError("missing_amount", "Provide an amount for at least one reactant.")
    ratios = {}
    for f, amt in amounts.items():
        f = normalize(f)
        if f not in react:
            raise ChemistryError("species_not_in_equation", f"{f} is not a reactant.", formula=f)
        a = _positive(amt, "amount")
        n = a * MASS_UNITS[unit] / molar_mass_exact(parse_formula(f)) if unit in MASS_UNITS else a * _unit(unit, AMOUNT_UNITS, "amount")
        ratios[f] = (n, n / react[f])
    lim = min(ratios, key=lambda k: ratios[k][1])
    extent = ratios[lim][1]
    products = []
    for s in bal["products"]:
        n = extent * s["coefficient"]
        M = molar_mass_exact(parse_formula(s["formula"]))
        products.append({"formula": s["formula"], "moles": _num(n), "mass_g": _num(n * M)})
    return {"balanced_equation": bal["balanced_equation"], "limiting_reagent": lim,
            "reactants": [{"formula": f, "moles": _num(v[0]), "moles_per_coefficient": _num(v[1])} for f, v in ratios.items()],
            "theoretical_yield": products, "validity": bal["validity"], "rounding_policy": ROUNDING_POLICY}
