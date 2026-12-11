"""Chemistry Engine API (PRD §11.4). All endpoints are deterministic and logged."""
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_optional_user
from app.models import ChemistryCalculationLog, User
from app.services.chemistry import engine, equation, lab

router = APIRouter(prefix="/chemistry", tags=["chemistry"])

MassUnit = Literal["g", "mg", "kg"]
AmountUnit = Literal["mol", "mmol"]
VolumeUnit = Literal["L", "mL"]


class FormulaIn(BaseModel):
    formula: str = Field(min_length=1, max_length=100)


class FromMassIn(FormulaIn):
    mass_g: float | None = Field(default=None, gt=0)
    mass: float | None = Field(default=None, gt=0)
    mass_unit: MassUnit = "g"


class FromMolesIn(FormulaIn):
    moles: float = Field(gt=0)
    amount_unit: AmountUnit = "mol"
    mass_unit: MassUnit = "g"


class ParticlesIn(BaseModel):
    moles: float | None = Field(default=None, gt=0)
    amount_unit: AmountUnit = "mol"
    particles: float | None = Field(default=None, gt=0)
    formula: str | None = Field(default=None, max_length=100)


class ConcentrationIn(BaseModel):
    volume: float = Field(gt=0)
    volume_unit: VolumeUnit = "L"
    moles: float | None = Field(default=None, gt=0)
    amount_unit: AmountUnit = "mol"
    formula: str | None = Field(default=None, max_length=100)
    mass: float | None = Field(default=None, gt=0)
    mass_unit: MassUnit = "g"


class EquationIn(BaseModel):
    equation: str = Field(min_length=3, max_length=300)


class StoichIn(EquationIn):
    known_formula: str = Field(min_length=1, max_length=100)
    amount: float = Field(gt=0)
    unit: Literal["g", "mg", "kg", "mol", "mmol"] = "g"


class LimitingIn(EquationIn):
    amounts: dict[str, float]
    unit: Literal["g", "mg", "kg", "mol", "mmol"] = "g"


def _log(db: Session, user: User | None, kind: str, inp: dict, out: dict):
    try:
        db.add(ChemistryCalculationLog(user_id=user.id if user else None, calculation_type=kind, input_json=inp,
                                       output_json={"result": out.get("result") or out.get("balanced_equation")}))
        db.commit()
    except Exception:
        db.rollback()
    return out


@router.post("/molar-mass")
def molar_mass(body: FormulaIn, db: Session = Depends(get_db), user: User | None = Depends(get_optional_user)):
    return _log(db, user, "molar_mass", body.model_dump(), engine.molar_mass(body.formula))


@router.post("/moles/from-mass")
def moles_from_mass(body: FromMassIn, db: Session = Depends(get_db), user: User | None = Depends(get_optional_user)):
    mass = body.mass if body.mass is not None else body.mass_g
    unit = body.mass_unit if body.mass is not None else "g"
    if mass is None:
        from app.services.chemistry.errors import ChemistryError
        raise ChemistryError("missing_amount", "Provide mass_g or mass.")
    return _log(db, user, "moles_from_mass", body.model_dump(), engine.moles_from_mass(body.formula, mass, unit))


@router.post("/mass/from-moles")
def mass_from_moles(body: FromMolesIn, db: Session = Depends(get_db), user: User | None = Depends(get_optional_user)):
    return _log(db, user, "mass_from_moles", body.model_dump(),
                engine.mass_from_moles(body.formula, body.moles, body.amount_unit, body.mass_unit))


@router.post("/particles/from-moles")
def particles(body: ParticlesIn, db: Session = Depends(get_db), user: User | None = Depends(get_optional_user)):
    if body.particles is not None:
        out = engine.moles_from_particles(body.particles)
    else:
        if body.moles is None:
            from app.services.chemistry.errors import ChemistryError
            raise ChemistryError("missing_amount", "Provide moles or particles.")
        out = engine.particles_from_moles(body.moles, body.amount_unit, body.formula or None)
    return _log(db, user, out["calculation_type"], body.model_dump(), out)


@router.post("/concentration")
def concentration(body: ConcentrationIn, db: Session = Depends(get_db), user: User | None = Depends(get_optional_user)):
    return _log(db, user, "concentration", body.model_dump(),
                engine.concentration(body.volume, body.volume_unit, body.moles, body.amount_unit, body.formula or None,
                                     body.mass, body.mass_unit))


@router.post("/equation/balance")
def balance(body: EquationIn, db: Session = Depends(get_db), user: User | None = Depends(get_optional_user)):
    return _log(db, user, "equation_balance", body.model_dump(), equation.balance(body.equation))


@router.post("/stoichiometry")
def stoichiometry(body: StoichIn, db: Session = Depends(get_db), user: User | None = Depends(get_optional_user)):
    return _log(db, user, "stoichiometry", body.model_dump(),
                equation.stoichiometry(body.equation, body.known_formula, body.amount, body.unit))


@router.post("/limiting-reagent")
def limiting(body: LimitingIn, db: Session = Depends(get_db), user: User | None = Depends(get_optional_user)):
    return _log(db, user, "limiting_reagent", body.model_dump(),
                equation.limiting_reagent(body.equation, body.amounts, body.unit))


# ---------------------------------------------------------------- virtual lab
class LabAmount(BaseModel):
    volume_ml: float | None = Field(default=None, gt=0, le=1000)
    concentration: float | None = Field(default=None, gt=0, le=6)
    mass_g: float | None = Field(default=None, gt=0, le=500)


class LabMixIn(BaseModel):
    a: str = Field(min_length=1, max_length=20)
    b: str = Field(min_length=1, max_length=20)
    amount_a: LabAmount | None = None
    amount_b: LabAmount | None = None
    language: Literal["en", "ko", "vi"] = "en"


@router.get("/lab/substances")
def lab_substances(language: Literal["en", "ko", "vi"] = "en"):
    return {"substances": lab.catalog(language), "suggested": [list(p) for p in lab.SUGGESTED]}


@router.post("/lab/mix")
def lab_mix(body: LabMixIn, db: Session = Depends(get_db), user: User | None = Depends(get_optional_user)):
    amounts = {k: v.model_dump(exclude_none=True) for k, v in (("a", body.amount_a), ("b", body.amount_b)) if v}
    out = lab.mix(body.a, body.b, body.language, amounts)
    return _log(db, user, "lab_mix", body.model_dump(), {**out, "balanced_equation": out.get("equation")})
