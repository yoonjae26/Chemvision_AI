"""Periodic table, molecule library and reaction library (read-only reference data)."""
from fastapi import APIRouter, HTTPException, Query

from app.repositories.datasets import elements, molecules, reactions
from app.services.chemistry import engine
from app.services.chemistry.formula import parse_formula

router = APIRouter()


def page(items: list, limit: int, offset: int) -> dict:
    return {"items": items[offset:offset + limit], "total": len(items), "limit": limit, "offset": offset}


@router.get("/elements", tags=["periodic-table"])
def list_elements(category: str | None = None, period: int | None = None, block: str | None = None,
                  limit: int = Query(200, ge=1, le=200), offset: int = Query(0, ge=0)):
    items = elements().elements
    if category:
        items = [e for e in items if e["category"] == category]
    if period:
        items = [e for e in items if e["period"] == period]
    if block:
        items = [e for e in items if e["block"] == block]
    return {**page(items, limit, offset), "source": elements().source}


@router.get("/elements/search", tags=["periodic-table"])
def search_elements(q: str = Query("", max_length=60), limit: int = Query(50, ge=1, le=200), offset: int = 0):
    return page(elements().search(q), limit, offset)


@router.get("/elements/categories", tags=["periodic-table"])
def element_categories():
    return {"categories": elements().categories()}


@router.get("/elements/{atomic_number}", tags=["periodic-table"])
def get_element(atomic_number: int):
    e = elements().by_number.get(atomic_number)
    if not e:
        raise HTTPException(404, "Element not found")
    neutrons = (e.get("mass_number_common") or round(e["atomic_mass"])) - e["atomic_number"]
    return {**e, "atomic_model": {
        "protons": e["atomic_number"], "neutrons": neutrons, "electrons": e["atomic_number"],
        "mass_number": e["atomic_number"] + neutrons, "shells": e["shells"],
        "note": "Simplified Bohr/shell model for education. Electrons are described by orbitals (probability "
                "distributions) in quantum mechanics, not fixed circular paths.",
        "isotope_note": "Neutron count shown for the most common (or longest-lived) isotope."}}


def _summary(m: dict) -> dict:
    return {k: m[k] for k in ("id", "formula", "name", "pubchem_cid", "smiles", "description", "structure_type")} | \
        {"molecular_weight": engine.molar_mass(m["formula"])["molar_mass_g_mol"], "atom_count": len(m["atoms"])}


@router.get("/molecules", tags=["molecules"])
def list_molecules(limit: int = Query(100, ge=1, le=200), offset: int = 0):
    return page([_summary(m) for m in molecules().molecules], limit, offset)


@router.get("/molecules/search", tags=["molecules"])
def search_molecules(q: str = Query("", max_length=60)):
    return {"items": [_summary(m) for m in molecules().search(q)]}


@router.get("/molecules/{mol_id}", tags=["molecules"])
def get_molecule(mol_id: str):
    m = molecules().by_id.get(mol_id)
    if not m:
        raise HTTPException(404, "Molecule not found")
    mm = engine.molar_mass(m["formula"])
    return {**_summary(m), "source": m["source"], "structure_note": m["structure_note"],
            "composition": mm["contributions"], "bond_count": len(m["bonds"])}


@router.get("/molecules/{mol_id}/structure", tags=["molecules"])
def get_structure(mol_id: str):
    m = molecules().by_id.get(mol_id)
    if not m:
        raise HTTPException(404, "Molecule not found")
    # Validate structure data before serving (atoms referenced by bonds exist, elements known).
    n = len(m["atoms"])
    assert all(0 <= b["a"] < n and 0 <= b["b"] < n for b in m["bonds"])
    assert all(a["element"] in elements().by_symbol for a in m["atoms"])
    return {"id": m["id"], "formula": m["formula"], "atoms": m["atoms"], "bonds": m["bonds"],
            "structure_type": m["structure_type"], "structure_note": m["structure_note"], "source": m["source"],
            "units": "angstrom"}


@router.post("/molecules/validate-formula", tags=["molecules"])
def validate_formula(body: dict):
    parsed = parse_formula(str(body.get("formula", "")))
    return {"valid": True, **parsed.to_dict()}


@router.get("/reactions", tags=["reactions"])
def list_reactions(type: str | None = None):
    items = reactions().reactions
    if type:
        items = [r for r in items if r["type"] == type]
    return {"items": items, "total": len(items)}
