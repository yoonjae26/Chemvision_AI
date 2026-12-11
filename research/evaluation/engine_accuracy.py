"""Chemistry Engine accuracy & performance check (PRD §24 'Test chemistry calculations').

Compares engine molar masses with independent reference values (PubChem 'Molecular Weight',
computed by PubChem from IUPAC atomic weights) and measures calculation latency
(NFR: standard calculations < 100 ms).

Usage (from chemvision-ai/backend, with its venv):  python ../research/evaluation/engine_accuracy.py
"""
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.services.chemistry import engine, equation  # noqa: E402

# PubChem reported molecular weights (g/mol), retrieved 2026-12; PubChem rounds to 2-3 decimals.
PUBCHEM_MW = {"H2O": 18.015, "CO2": 44.009, "O2": 31.998, "N2": 28.014, "H2": 2.016, "NH3": 17.031, "CH4": 16.043,
              "C2H5OH": 46.07, "C6H12O6": 180.16, "HCl": 36.46, "NaCl": 58.44, "H2SO4": 98.08, "CH3COOH": 60.05}


def main():
    rows = []
    for f, ref in PUBCHEM_MW.items():
        v = engine.molar_mass(f)["molar_mass_g_mol"]
        rows.append({"formula": f, "engine": v, "pubchem": ref, "abs_diff": round(abs(v - ref), 4),
                     "within_rounding": abs(v - ref) <= 0.011})
    lat = []
    for _ in range(300):
        t0 = time.perf_counter()
        engine.moles_from_mass("C6H12O6", 90)
        lat.append((time.perf_counter() - t0) * 1000)
    bal = []
    for _ in range(50):
        t0 = time.perf_counter()
        equation.balance("KMnO4 + HCl -> KCl + MnCl2 + H2O + Cl2")
        bal.append((time.perf_counter() - t0) * 1000)
    report = {
        "molar_mass_vs_pubchem": rows,
        "all_within_pubchem_rounding": all(r["within_rounding"] for r in rows),
        "mole_calc_latency_ms": {"median": round(statistics.median(lat), 3), "p95": round(sorted(lat)[int(.95 * len(lat))], 3)},
        "balance_latency_ms": {"median": round(statistics.median(bal), 2), "max": round(max(bal), 2)},
        "nfr_under_100ms": max(lat) < 100 and max(bal) < 100,
    }
    out = ROOT / "research/results/engine_accuracy.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
