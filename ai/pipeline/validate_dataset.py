"""Dataset quality gate (spec §5.4).  Exit code 1 if any error is found.

    python ai/pipeline/validate_dataset.py ai/outputs/dataset/all.jsonl
    python ai/pipeline/validate_dataset.py --splits ai/outputs/dataset   # + train/val/test leakage

Checks: invalid JSONL, schema fields, duplicates (sample_id and normalised question),
missing language / concept_id / reference, invalid chemical formulas, numeric answers
that do not match a recomputation by the engine, unit consistency, translation
consistency (all languages of one group share one verified result), and leakage.
"""
import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import os  # noqa: E402
os.environ.setdefault("AI_PROVIDER", "offline")
sys.path.insert(0, str(Path(__file__).parent))
from common import LANGS, SCHEMA_FIELDS, norm_q, read_jsonl  # noqa: E402

from app.services.ai import tools  # noqa: E402
from app.services.chemistry.errors import ChemistryError  # noqa: E402
from app.services.chemistry.formula import parse_formula  # noqa: E402

UNITS = {"calculate_molar_mass": "g/mol", "calculate_moles": "mol", "calculate_mass": "g",
         "calculate_concentration": "mol/L", "calculate_particles": "particles", "stoichiometry": "g",
         "balance_equation": ""}
FORMULA_IN_TEXT = re.compile(r"(?<![A-Za-z])(?:[A-Z][a-z]?\d*|\((?:[A-Z][a-z]?\d*)+\)\d*){2,}(?![a-z])")


def _q(r):
    return next((m["content"] for m in r.get("messages", []) if m.get("role") == "user"), "")


def recompute(tc: dict) -> dict | None:
    rec = tools.execute({"tool": tc["tool"], "arguments": tc["arguments"]})
    if not rec["ok"]:
        return None
    res = rec["result"]
    if tc["tool"] == "stoichiometry":
        sp = next(s for s in res["species"] if s["formula"] == tc["target"])
        return {"value": sp["mass_g"], "unit": "g"}
    if tc["tool"] == "balance_equation":
        return {"display": res["balanced_equation"], "unit": ""}
    return res["result"]


def check(rows: list[dict], bad_lines: list) -> dict:
    errors, warnings = defaultdict(list), defaultdict(list)
    for ln, msg in bad_lines:
        errors["invalid_jsonl"].append(f"line {ln}: {msg}")
    ids, qs = Counter(r.get("sample_id") for r in rows), Counter((r.get("language"), norm_q(_q(r))) for r in rows)
    for k, c in ids.items():
        if c > 1:
            errors["duplicate_sample_id"].append(k)
    for k, c in qs.items():
        if c > 1:
            errors["duplicate_question"].append(k[1][:80])
    by_group = defaultdict(list)
    for r in rows:
        s = r.get("sample_id", "?")
        missing = [f for f in SCHEMA_FIELDS if f not in r]
        if missing:
            errors["schema_missing_fields"].append(f"{s}: {missing}")
        if r.get("language") not in LANGS:
            errors["missing_language"].append(s)
        if not r.get("concept_id"):
            errors["missing_concept_id"].append(s)
        if not (r.get("reference") or {}).get("source"):
            errors["missing_reference"].append(s)
        roles = [m.get("role") for m in r.get("messages", [])]
        if roles[-2:] != ["user", "assistant"] or any(not m.get("content") for m in r.get("messages", [])):
            errors["bad_messages"].append(s)
        for f in (x for x in FORMULA_IN_TEXT.findall(_q(r)) if re.search(r"[0-9a-z]", x)):
            try:
                parse_formula(f)
            except ChemistryError:
                errors["invalid_formula"].append(f"{s}: {f}")
        exp = r.get("expected_answer") or {}
        tc = exp.get("tool_call")
        if tc:
            want = recompute(tc)
            got = exp.get("result") or {}
            if want is None:
                errors["tool_call_fails"].append(s)
            elif "value" in want:
                if not isinstance(got.get("value"), (int, float)) or abs(got["value"] - want["value"]) > 1e-9 * max(1, abs(want["value"])):
                    errors["wrong_numeric_answer"].append(f"{s}: {got.get('value')} != {want['value']}")
                if got.get("unit") != UNITS.get(tc["tool"], got.get("unit")):
                    errors["inconsistent_unit"].append(f"{s}: {got.get('unit')} for {tc['tool']}")
                display = str(got.get("display", ""))
                if display.split(" ")[0] not in exp.get("text", ""):
                    errors["answer_text_mismatch"].append(s)
            elif want.get("display") != got.get("display"):
                errors["wrong_balanced_equation"].append(s)
        if r.get("group_id"):
            by_group[r["group_id"]].append(r)
    for g, rs in by_group.items():
        results = {json.dumps((x.get("expected_answer") or {}).get("result"), sort_keys=True) for x in rs}
        if len(results) > 1:
            errors["translation_inconsistency"].append(g)
        langs = {x["language"] for x in rs}
        if langs != set(LANGS) and not g.startswith("know:") and not g.startswith("teach:"):
            warnings["group_missing_language"].append(f"{g}: {sorted(langs)}")
    return {"records": len(rows), "errors": {k: v[:20] + ([f"... +{len(v) - 20}"] if len(v) > 20 else [])
                                              for k, v in errors.items()},
            "error_counts": {k: len(v) for k, v in errors.items()},
            "warning_counts": {k: len(v) for k, v in warnings.items()},
            "by_language": dict(Counter(r.get("language") for r in rows)),
            "by_category": dict(Counter(r.get("category") for r in rows))}


def leakage(split_dir: Path) -> dict:
    sets = {}
    for name in ("train", "val", "test"):
        rows, _ = read_jsonl(split_dir / f"{name}.jsonl")
        sets[name] = rows
    out = {}
    for a, b in (("train", "val"), ("train", "test"), ("val", "test")):
        ga = {r["group_id"] for r in sets[a]}
        qa = {norm_q(_q(r)) for r in sets[a]}
        out[f"{a}/{b}"] = {"shared_groups": len(ga & {r["group_id"] for r in sets[b]}),
                           "shared_questions": len(qa & {norm_q(_q(r)) for r in sets[b]})}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?")
    ap.add_argument("--splits")
    a = ap.parse_args()
    ok = True
    if a.path:
        rows, bad = read_jsonl(Path(a.path))
        rep = check(rows, bad)
        print(json.dumps(rep, ensure_ascii=False, indent=1))
        ok = not rep["error_counts"]
    if a.splits:
        lk = leakage(Path(a.splits))
        print(json.dumps({"leakage": lk}, indent=1))
        ok = ok and all(v["shared_groups"] == 0 and v["shared_questions"] == 0 for v in lk.values())
    print("RESULT:", "PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
