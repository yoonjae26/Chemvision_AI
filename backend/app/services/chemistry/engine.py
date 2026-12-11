"""Deterministic Chemistry Engine: molar mass, mole, particle and concentration
calculations.  Every authoritative number in ChemVision comes from here — the AI
layer only explains these results, it never produces them.

Precision policy: arithmetic uses Python Decimal (28 significant digits) on the
IUPAC conventional atomic weights. Molar masses are reported to 3 decimal places
(g/mol); derived quantities are reported to 4 significant figures. Unrounded values
are returned alongside (`value_exact`) so nothing is lost.
"""
from decimal import Decimal, getcontext

from app.repositories.datasets import elements
from app.services.chemistry.errors import ChemistryError
from app.services.chemistry.formula import ParsedFormula, parse_formula

getcontext().prec = 28

AVOGADRO = Decimal("6.02214076E23")  # exact, SI 2019
ROUNDING_POLICY = ("Calculated with exact decimal arithmetic from IUPAC conventional atomic weights. "
                   "Molar mass shown to 3 decimal places; results shown to 4 significant figures.")

MASS_UNITS = {"g": Decimal(1), "mg": Decimal("0.001"), "kg": Decimal(1000)}
AMOUNT_UNITS = {"mol": Decimal(1), "mmol": Decimal("0.001")}
VOLUME_UNITS = {"L": Decimal(1), "mL": Decimal("0.001")}


# ---------- number formatting ----------

def sig(x: Decimal, n: int = 4) -> Decimal:
    if x == 0:
        return Decimal(0)
    return Decimal(f"{x:.{n}g}") if abs(x) < Decimal("1e21") else Decimal(f"{x:.{n - 1}E}")


def fmt(x: Decimal, n: int = 4) -> str:
    """Readable scientific notation, e.g. 6.022 × 10^23."""
    if x == 0:
        return "0"
    ax = abs(x)
    if Decimal("0.001") <= ax < Decimal("1e6"):
        s = f"{x:.{n}g}"
        if "e" in s or "E" in s:
            s = f"{x:.{n}f}".rstrip("0").rstrip(".")
        return s
    mant, exp = f"{x:.{n - 1}e}".split("e")
    return f"{mant} × 10^{int(exp)}"


def _num(x: Decimal, n: int = 4) -> float:
    return float(sig(x, n))


def _step(key: str, description: str, expression: str, value: Decimal | None, unit: str, n: int = 4, **params):
    return {"key": key, "description": description, "expression": expression,
            "value": None if value is None else _num(value, n),
            "display": None if value is None else fmt(value, n), "unit": unit, "params": params}


def _positive(value, name: str, allow_zero: bool = False) -> Decimal:
    try:
        d = Decimal(str(value))
    except Exception:
        raise ChemistryError("invalid_number", f"{name} must be a number.", field=name)
    if not d.is_finite() or d < 0 or (d == 0 and not allow_zero):
        raise ChemistryError("non_positive_value", f"{name} must be greater than zero.", field=name)
    return d


def _unit(unit: str, table: dict, name: str) -> Decimal:
    if unit not in table:
        raise ChemistryError("unsupported_unit", f"Unsupported unit '{unit}' for {name}. Use one of {list(table)}.",
                             field=name, allowed=list(table))
    return table[unit]


# ---------- molar mass ----------

def molar_mass_exact(parsed: ParsedFormula) -> Decimal:
    repo = elements()
    return sum((repo.mass(el) * n for el, n in parsed.elements.items()), Decimal(0))


def molar_mass(formula: str) -> dict:
    parsed = parse_formula(formula)
    repo = elements()
    contributions, steps, warnings = [], [], []
    total = Decimal(0)
    for el, n in parsed.elements.items():
        m = repo.mass(el)
        sub = m * n
        total += sub
        e = repo.by_symbol[el]
        if e.get("atomic_mass_is_estimate"):
            warnings.append({"key": "warn.estimated_mass", "message":
                             f"{el} has no stable isotopes; its mass number is used as an estimate.", "params": {"symbol": el}})
        contributions.append({"symbol": el, "count": n, "atomic_mass": float(m), "subtotal": float(round(sub, 3)),
                              "mass_percent": None, "name": e["name"]})
        steps.append(_step("step.element_contribution", f"{el}: {m} × {n}", f"{m} × {n} = {round(sub, 3)}",
                           sub, "g/mol", 6, symbol=el, atomic_mass=str(m), count=n))
    for c in contributions:
        c["mass_percent"] = float(round(Decimal(str(c["subtotal"])) / total * 100, 2))
    mm = round(total, 3)
    steps.append(_step("step.sum_molar_mass", "Add the contributions: M = Σ(atomic mass × count)",
                       " + ".join(f"{round(Decimal(str(c['subtotal'])), 3)}" for c in contributions) + f" = {mm}",
                       total, "g/mol", 6))
    return {"calculation_type": "molar_mass", "formula": parsed.formula, "parsed": parsed.to_dict(),
            "formula_used": "M = Σ (atomic_mass_i × atom_count_i)", "inputs": {"formula": parsed.formula},
            "contributions": contributions, "molar_mass_g_mol": float(mm), "value_exact": str(total),
            "result": {"value": float(mm), "unit": "g/mol", "display": f"{mm} g/mol"},
            "steps": steps, "rounding_policy": ROUNDING_POLICY, "warnings": warnings}


def _mm_step(parsed: ParsedFormula, M: Decimal) -> dict:
    return _step("step.molar_mass", f"Molar mass of {parsed.formula}", f"M({parsed.formula}) = {round(M, 3)} g/mol",
                 round(M, 3), "g/mol", 6, formula=parsed.formula)


# ---------- mole calculations ----------

def moles_from_mass(formula: str, mass: float, mass_unit: str = "g") -> dict:
    parsed = parse_formula(formula)
    m_in = _positive(mass, "mass")
    m_g = m_in * _unit(mass_unit, MASS_UNITS, "mass")
    M = molar_mass_exact(parsed)
    n = m_g / M
    N = n * AVOGADRO
    steps = [_mm_step(parsed, M)]
    if mass_unit != "g":
        steps.append(_step("step.convert_mass", f"Convert {m_in} {mass_unit} to grams", f"{m_in} {mass_unit} = {m_g} g", m_g, "g", 6))
    steps.append(_step("step.divide_mass", "Divide mass by molar mass: n = m / M",
                       f"n = {fmt(m_g, 6)} g ÷ {round(M, 3)} g/mol = {fmt(n)} mol", n, "mol"))
    steps.append(_step("step.particles", "Number of particles: N = n × NA",
                       f"N = {fmt(n)} mol × 6.02214076 × 10^23 mol⁻¹ = {fmt(N)}", N, "particles"))
    return {"calculation_type": "moles_from_mass", "formula": parsed.formula,
            "inputs": {"formula": parsed.formula, "mass": float(m_in), "mass_unit": mass_unit},
            "formula_used": "n = m / M", "molar_mass_g_mol": float(round(M, 3)), "mass_g": float(m_g),
            "moles": _num(n), "particles": _num(N), "value_exact": str(n),
            "result": {"value": _num(n), "unit": "mol", "display": f"{fmt(n)} mol"},
            "steps": steps, "rounding_policy": ROUNDING_POLICY, "warnings": []}


def mass_from_moles(formula: str, moles: float, amount_unit: str = "mol", mass_unit: str = "g") -> dict:
    parsed = parse_formula(formula)
    n_in = _positive(moles, "moles")
    n = n_in * _unit(amount_unit, AMOUNT_UNITS, "amount")
    out_factor = _unit(mass_unit, MASS_UNITS, "mass")
    M = molar_mass_exact(parsed)
    m_g = n * M
    m_out = m_g / out_factor
    steps = [_mm_step(parsed, M)]
    if amount_unit != "mol":
        steps.append(_step("step.convert_amount", f"Convert {n_in} {amount_unit} to mol", f"{n_in} {amount_unit} = {n} mol", n, "mol", 6))
    steps.append(_step("step.multiply_moles", "Multiply moles by molar mass: m = n × M",
                       f"m = {fmt(n, 6)} mol × {round(M, 3)} g/mol = {fmt(m_g)} g", m_g, "g"))
    if mass_unit != "g":
        steps.append(_step("step.convert_mass_out", f"Convert to {mass_unit}", f"{fmt(m_g)} g = {fmt(m_out)} {mass_unit}", m_out, mass_unit))
    return {"calculation_type": "mass_from_moles", "formula": parsed.formula,
            "inputs": {"formula": parsed.formula, "moles": float(n_in), "amount_unit": amount_unit, "mass_unit": mass_unit},
            "formula_used": "m = n × M", "molar_mass_g_mol": float(round(M, 3)), "moles": float(n),
            "mass": _num(m_out), "mass_g": _num(m_g), "particles": _num(n * AVOGADRO), "value_exact": str(m_out),
            "result": {"value": _num(m_out), "unit": mass_unit, "display": f"{fmt(m_out)} {mass_unit}"},
            "steps": steps, "rounding_policy": ROUNDING_POLICY, "warnings": []}


def particles_from_moles(moles: float, amount_unit: str = "mol", formula: str | None = None) -> dict:
    n_in = _positive(moles, "moles")
    n = n_in * _unit(amount_unit, AMOUNT_UNITS, "amount")
    N = n * AVOGADRO
    steps = []
    if amount_unit != "mol":
        steps.append(_step("step.convert_amount", f"Convert {n_in} {amount_unit} to mol", f"{n_in} {amount_unit} = {n} mol", n, "mol", 6))
    steps.append(_step("step.particles", "Number of particles: N = n × NA",
                       f"N = {fmt(n, 6)} mol × 6.02214076 × 10^23 mol⁻¹ = {fmt(N)}", N, "particles"))
    out = {"calculation_type": "particles_from_moles", "inputs": {"moles": float(n_in), "amount_unit": amount_unit},
           "formula_used": "N = n × NA", "avogadro_constant": "6.02214076e23", "moles": float(n),
           "particles": _num(N), "value_exact": str(N),
           "result": {"value": _num(N), "unit": "particles", "display": fmt(N)},
           "steps": steps, "rounding_policy": ROUNDING_POLICY, "warnings": []}
    if formula:
        parsed = parse_formula(formula)
        out["formula"] = parsed.formula
        out["atoms"] = {el: _num(N * c) for el, c in parsed.elements.items()}
        out["steps"].append(_step("step.atoms_per_particle",
                                  f"Each {parsed.formula} contains {parsed.atom_count} atoms",
                                  f"atoms = {fmt(N)} × {parsed.atom_count} = {fmt(N * parsed.atom_count)}",
                                  N * parsed.atom_count, "atoms", formula=parsed.formula, count=parsed.atom_count))
    return out


def moles_from_particles(particles: float) -> dict:
    N = _positive(particles, "particles")
    n = N / AVOGADRO
    return {"calculation_type": "moles_from_particles", "inputs": {"particles": float(N)},
            "formula_used": "n = N / NA", "moles": _num(n), "particles": float(N), "value_exact": str(n),
            "result": {"value": _num(n), "unit": "mol", "display": f"{fmt(n)} mol"},
            "steps": [_step("step.particles_to_moles", "Divide particles by Avogadro's constant: n = N / NA",
                            f"n = {fmt(N)} ÷ 6.02214076 × 10^23 mol⁻¹ = {fmt(n)} mol", n, "mol")],
            "rounding_policy": ROUNDING_POLICY, "warnings": []}


def concentration(volume: float, volume_unit: str = "L", moles: float | None = None, amount_unit: str = "mol",
                  formula: str | None = None, mass: float | None = None, mass_unit: str = "g") -> dict:
    V_in = _positive(volume, "volume")
    V = V_in * _unit(volume_unit, VOLUME_UNITS, "volume")
    steps, inputs = [], {"volume": float(V_in), "volume_unit": volume_unit}
    if moles is not None:
        n = _positive(moles, "moles") * _unit(amount_unit, AMOUNT_UNITS, "amount")
        inputs.update(moles=float(moles), amount_unit=amount_unit)
        if formula:
            inputs["formula"] = parse_formula(formula).formula
    elif formula and mass is not None:
        sub = moles_from_mass(formula, mass, mass_unit)
        n = Decimal(sub["value_exact"])
        steps.extend(sub["steps"][:-1])  # molar mass + n = m/M (skip particle step)
        inputs.update(formula=sub["formula"], mass=float(mass), mass_unit=mass_unit)
    else:
        raise ChemistryError("missing_amount", "Provide either moles, or a formula together with a mass.")
    if volume_unit != "L":
        steps.append(_step("step.convert_volume", f"Convert {V_in} {volume_unit} to liters",
                           f"{V_in} {volume_unit} = {V} L", V, "L", 6))
    C = n / V
    steps.append(_step("step.concentration", "Divide moles by volume in liters: C = n / V",
                       f"C = {fmt(n)} mol ÷ {fmt(V, 6)} L = {fmt(C)} mol/L", C, "mol/L"))
    return {"calculation_type": "concentration", "inputs": inputs, "formula_used": "C = n / V",
            "moles": _num(n), "volume_l": float(V), "concentration_mol_l": _num(C), "value_exact": str(C),
            "result": {"value": _num(C), "unit": "mol/L", "display": f"{fmt(C)} mol/L"},
            "steps": steps, "rounding_policy": ROUNDING_POLICY, "warnings": []}
