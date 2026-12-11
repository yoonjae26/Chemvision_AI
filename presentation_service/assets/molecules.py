"""Molecular illustrations from RDKit (spec §14 stage 5).

Structures are never invented: the image is drawn from a SMILES string that comes
from the curated PubChem-sourced molecule library, and RDKit's computed formula
must equal the library formula before the image is accepted."""
from pathlib import Path

from rdkit import Chem
from rdkit.Chem import Draw, rdDepictor
from rdkit.Chem.rdMolDescriptors import CalcMolFormula


class AssetError(ValueError):
    pass


def _hill(formula: str) -> str:
    return formula.replace(" ", "")


def molecule_png(smiles: str, expected_formula: str, out: Path, size: int = 600) -> dict:
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise AssetError(f"RDKit could not parse SMILES {smiles!r}")
    computed = CalcMolFormula(mol)
    # Ion pairs (e.g. [Na+].[Cl-]) report charges in the formula: strip them for comparison.
    if computed.replace("+", "").replace("-", "") not in {_hill(expected_formula), *_alt(expected_formula)}:
        raise AssetError(f"formula mismatch: RDKit {computed} vs library {expected_formula}")
    heavy = mol.GetNumHeavyAtoms()
    if heavy <= 12:  # show hydrogens for small teaching molecules
        mol = Chem.AddHs(mol)
    rdDepictor.Compute2DCoords(mol)
    d = Draw.rdMolDraw2D.MolDraw2DCairo(size, size)
    o = d.drawOptions()
    o.bondLineWidth = 3
    o.minFontSize = 26
    o.maxFontSize = 40
    o.padding = 0.12
    o.clearBackground = False
    d.DrawMolecule(mol)
    d.FinishDrawing()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(d.GetDrawingText())
    return {"path": str(out), "computed_formula": computed, "source": "RDKit 2D depiction of PubChem SMILES"}


def _alt(formula: str) -> set[str]:
    """Hill-order variants for formulas written in teaching order (C2H5OH → C2H6O)."""
    mol_counts: dict[str, int] = {}
    import re
    for sym, n in re.findall(r"([A-Z][a-z]?)(\d*)", formula):
        mol_counts[sym] = mol_counts.get(sym, 0) + int(n or 1)
    keys = sorted(mol_counts, key=lambda s: (0 if s == "C" else 1 if s == "H" else 2, s)) if "C" in mol_counts \
        else sorted(mol_counts)
    return {"".join(f"{k}{mol_counts[k] if mol_counts[k] > 1 else ''}" for k in keys)}
