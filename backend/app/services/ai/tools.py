"""Chemistry tool registry (spec §8).  The LLM never computes: it requests a tool call
{"tool": name, "arguments": {...}}, the arguments are validated by a pydantic model,
the deterministic engine runs, and every call is returned as a traceable record
(tool, arguments, result, engine version, duration).  Unsupported input yields a
structured error, never an exception or a guessed number."""
import time
from typing import Callable, Literal

import pint
from pydantic import BaseModel, Field, ValidationError

from app.repositories.datasets import molecules
from app.services.chemistry import engine, equation
from app.services.chemistry.errors import ChemistryError

ENGINE_VERSION = "chemvision-engine-1.1 (IUPAC 2021 conventional atomic weights, Decimal)"
ureg = pint.UnitRegistry()
ALLOWED_DIMENSIONS = {"[mass]", "[length] ** 3", "[substance]", "[substance] / [length] ** 3", "[temperature]",
                      "[mass] / [length] / [time] ** 2", "[mass] / [substance]", "[length]"}


class MolarMassArgs(BaseModel):
    formula: str = Field(min_length=1, max_length=60)


class MolesArgs(BaseModel):
    formula: str = Field(min_length=1, max_length=60)
    mass: float = Field(gt=0, lt=1e9)
    mass_unit: Literal["g", "mg", "kg"] = "g"


class MassArgs(BaseModel):
    formula: str = Field(min_length=1, max_length=60)
    moles: float = Field(gt=0, lt=1e9)
    amount_unit: Literal["mol", "mmol"] = "mol"


class ParticlesArgs(BaseModel):
    moles: float = Field(gt=0, lt=1e9)
    formula: str | None = None


class ConcentrationArgs(BaseModel):
    volume: float = Field(gt=0, lt=1e9)
    volume_unit: Literal["L", "mL"] = "L"
    moles: float | None = Field(default=None, gt=0)
    formula: str | None = None
    mass: float | None = Field(default=None, gt=0)
    mass_unit: Literal["g", "mg", "kg"] = "g"


class UnitArgs(BaseModel):
    value: float
    from_unit: str = Field(max_length=30)
    to_unit: str = Field(max_length=30)


class EquationArgs(BaseModel):
    equation: str = Field(min_length=3, max_length=200)


class StoichArgs(BaseModel):
    equation: str = Field(min_length=3, max_length=200)
    known_formula: str
    amount: float = Field(gt=0)
    unit: Literal["g", "mol"] = "g"


class LimitingArgs(BaseModel):
    equation: str = Field(min_length=3, max_length=200)
    amounts: dict[str, float] = Field(min_length=2, max_length=4)  # reactant formula -> amount
    unit: Literal["g", "mol"] = "g"


class StructureArgs(BaseModel):
    query: str = Field(min_length=1, max_length=60)  # formula, name or library id


def _convert(a: UnitArgs) -> dict:
    try:
        q = ureg.Quantity(a.value, a.from_unit)
    except (pint.errors.UndefinedUnitError, AttributeError, ValueError):
        raise ChemistryError("unknown_unit", f"Unknown unit '{a.from_unit}'")
    dim = str(q.dimensionality)
    if dim not in ALLOWED_DIMENSIONS:
        raise ChemistryError("unsupported_unit", f"Units of dimension {dim} are not supported")
    try:
        r = q.to(a.to_unit)
    except pint.errors.DimensionalityError:
        raise ChemistryError("incompatible_units", f"Cannot convert {a.from_unit} to {a.to_unit}")
    except (pint.errors.UndefinedUnitError, AttributeError, ValueError):
        raise ChemistryError("unknown_unit", f"Unknown unit '{a.from_unit}' or '{a.to_unit}'")
    return {"value": float(f"{r.magnitude:.6g}"), "unit": a.to_unit, "input": {"value": a.value, "unit": a.from_unit},
            "formula_used": f"{a.from_unit} → {a.to_unit} (Pint)"}


def _structure(a: StructureArgs) -> dict:
    """Molecular structure from the curated PubChem-sourced library, checked by RDKit.
    Never invents a structure for an unknown query."""
    from rdkit import Chem
    from rdkit.Chem import Descriptors, rdMolDescriptors
    q = a.query.strip().lower()
    hits = [m for m in molecules().molecules if q in (m["id"], m["formula"].lower())
            or q in {v.lower() for v in m["name"].values()}]
    if not hits:
        raise ChemistryError("structure_not_in_library",
                             "No verified structure for this query in the ChemVision molecule library.", query=a.query)
    m = hits[0]
    mol = Chem.MolFromSmiles(m["smiles"])
    return {"id": m["id"], "formula": m["formula"], "name": m["name"], "smiles": m["smiles"],
            "rdkit_formula": rdMolDescriptors.CalcMolFormula(mol), "rdkit_mol_weight": round(Descriptors.MolWt(mol), 3),
            "heavy_atoms": mol.GetNumHeavyAtoms(), "bonds": len(m["bonds"]), "atoms_3d": len(m["atoms"]),
            "source": m["source"], "structure_note": m.get("structure_note")}


def _limiting(a: LimitingArgs) -> dict:
    return equation.limiting_reagent(a.equation, a.amounts, a.unit)


TOOLS: dict[str, tuple[type[BaseModel], Callable, str]] = {
    "calculate_molar_mass": (MolarMassArgs, lambda a: engine.molar_mass(a.formula), "Molar mass of a formula (g/mol)."),
    "calculate_moles": (MolesArgs, lambda a: engine.moles_from_mass(a.formula, a.mass, a.mass_unit), "Moles from mass."),
    "calculate_mass": (MassArgs, lambda a: engine.mass_from_moles(a.formula, a.moles, a.amount_unit), "Mass from moles."),
    "calculate_particles": (ParticlesArgs, lambda a: engine.particles_from_moles(a.moles, "mol", formula=a.formula),
                            "Number of particles from moles (Avogadro)."),
    "calculate_concentration": (ConcentrationArgs, lambda a: engine.concentration(
        a.volume, a.volume_unit, moles=a.moles, formula=a.formula, mass=a.mass, mass_unit=a.mass_unit),
        "Molar concentration c = n / V."),
    "convert_units": (UnitArgs, _convert, "Unit conversion for mass, volume, amount, concentration, temperature, pressure."),
    "balance_equation": (EquationArgs, lambda a: equation.balance(a.equation), "Balance a chemical equation."),
    "stoichiometry": (StoichArgs, lambda a: equation.stoichiometry(a.equation, a.known_formula, a.amount, a.unit),
                      "Amounts of every species from one known quantity."),
    "limiting_reagent": (LimitingArgs, _limiting, "Limiting reagent and theoretical yield."),
    "molecular_structure": (StructureArgs, _structure, "Verified molecular structure (PubChem + RDKit)."),
}


def tool_specs() -> list[dict]:
    """JSON-schema tool descriptions for the LLM prompt (OpenAI-compatible `tools` format)."""
    return [{"type": "function", "function": {"name": n, "description": d, "parameters": m.model_json_schema()}}
            for n, (m, _, d) in TOOLS.items()]


def execute(call: dict) -> dict:
    """Run one tool call; always returns a trace record."""
    name = call.get("tool") or call.get("name")
    args = call.get("arguments") or {}
    t0 = time.perf_counter()
    rec = {"tool": name, "arguments": args, "engine_version": ENGINE_VERSION}
    if name not in TOOLS:
        return {**rec, "ok": False, "error": {"code": "unknown_tool", "message": f"Unknown tool '{name}'"}, "ms": 0}
    model, fn, _ = TOOLS[name]
    try:
        parsed = model.model_validate(args)
        result = fn(parsed)
        rec.update(ok=True, result=result)
    except ValidationError as e:
        rec.update(ok=False, error={"code": "invalid_arguments", "message": e.errors()[0]["msg"],
                                    "details": [x["loc"] for x in e.errors()]})
    except ChemistryError as e:
        rec.update(ok=False, error=e.to_dict())
    rec["ms"] = round((time.perf_counter() - t0) * 1000, 3)
    return rec


CALC_TO_TOOL = {"molar_mass": "calculate_molar_mass", "moles_from_mass": "calculate_moles",
                "mass_from_moles": "calculate_mass", "particles_from_moles": "calculate_particles",
                "concentration": "calculate_concentration", "equation_balance": "balance_equation",
                "stoichiometry": "stoichiometry"}


def trace_from_calc(calc: dict | None) -> list[dict]:
    """Describe a deterministic-router engine result as a tool-call trace record."""
    if not calc:
        return []
    ct = calc.get("calculation_type")
    return [{"tool": CALC_TO_TOOL.get(ct, ct), "arguments": calc.get("inputs") or calc.get("known") or
             {"equation": calc.get("balanced_equation")}, "ok": ct != "error",
             "result_summary": (calc.get("result") or {}).get("display") or calc.get("balanced_equation"),
             "engine_version": ENGINE_VERSION, "router": "deterministic"}]
