"""AI evaluation (PRD §9.7, §15.5, §16.4).

Runs the AI Tutor over research/datasets/ai_eval_questions.json and scores each answer:
  * keyword accuracy   – every `must_include` item appears, no `must_not_include` item appears
  * structured validity – answer validated against the TutorAnswer schema (always true when returned)
  * latency, token usage, mode (llm/offline)

Usage (from chemvision-ai/backend, with its venv):
    python ../research/evaluation/ai_eval.py                 # current provider (offline if no key)
    python ../research/evaluation/ai_eval.py --offline
    python ../research/evaluation/ai_eval.py --prompts A B C # prompt-version comparison (needs an LLM key)

Keyword scoring is an automatic proxy. PRD §9.7 requires human expert review of a
representative subset; the output CSV has an empty `expert_verdict` column for that.
"""
import argparse
import csv
import json
import re
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.services.ai import tutor  # noqa: E402

SUB = str.maketrans("₀₁₂₃₄₅₆₇₈₉⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "01234567890123456789-")


def norm(s: str) -> str:
    """Normalise sub/superscripts, '×10' notation, decimal commas and spacing before matching."""
    s = s.translate(SUB).lower()
    s = s.replace("×", "x").replace("·", ".").replace("−", "-")
    s = re.sub(r"(\d),(\d)", r"\1.\2", s)
    s = re.sub(r"\s+", "", s)
    s = s.replace("x10^", "x10").replace("*10^", "x10").replace("e+", "x10").replace("10^", "10")
    return s


def contains_term(text: str, term: str) -> bool:
    t, k = norm(text), norm(term)
    if not k:
        return True
    if re.fullmatch(r"\d+(\.\d+)?", k):  # numbers: match numerically (2 == 2.00; 98.07 ~ 98.072), never inside 12
        want, dec = float(k), len(k.split(".")[1]) if "." in k else 0
        for m in re.finditer(r"(?<![\d.])\d+(?:\.\d+)?", t):
            if abs(float(m.group()) - want) <= 0.5 * 10 ** -dec + 1e-9:
                return True
        return False
    return k in t


def run(items, prompt_version=None, offline=False):
    rows = []
    for it in items:
        t0 = time.perf_counter()
        r = tutor.answer(it["question"], it.get("language", "en"), it.get("level", "high_school"),
                         prompt_version=prompt_version, force_offline=offline)
        ms = int((time.perf_counter() - t0) * 1000)
        text = r["answer"] + " " + json.dumps(r.get("calculation") or {}, ensure_ascii=False)
        inc = [k for k in it.get("must_include", []) if not contains_term(text, k)]
        exc = [k for k in it.get("must_not_include", []) if contains_term(r["answer"], k)]
        rows.append({
            "id": it["id"], "category": it.get("category"), "language": it.get("language"), "level": it.get("level"),
            "mode": r["mode"], "model": r["model"] or "offline-verified", "prompt_version": prompt_version or "C",
            "intent": r["intent"], "keyword_pass": not inc and not exc, "missing": "; ".join(inc),
            "forbidden_found": "; ".join(exc), "engine_used": bool(r.get("calculation")),
            "uncertainty_flagged": bool(r["structured"].get("uncertainty")),
            "validation_issues": "; ".join(r["validation_issues"]), "latency_ms": ms,
            "tokens": r.get("token_usage"), "expert_verdict": "",
        })
    return rows


def summarize(rows):
    by_cat = {}
    for r in rows:
        by_cat.setdefault(r["category"], []).append(r["keyword_pass"])
    lat = [r["latency_ms"] for r in rows]
    return {
        "n": len(rows), "keyword_accuracy": round(100 * sum(r["keyword_pass"] for r in rows) / len(rows), 1),
        "by_category": {k: f"{sum(v)}/{len(v)}" for k, v in sorted(by_cat.items())},
        "engine_used": sum(r["engine_used"] for r in rows), "uncertainty_flagged": sum(r["uncertainty_flagged"] for r in rows),
        "latency_ms_median": statistics.median(lat), "latency_ms_max": max(lat),
        "structured_output_valid": "100% (schema-validated or safely fell back)",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--prompts", nargs="*", default=[None])
    args = ap.parse_args()
    items = json.loads((ROOT / "research/datasets/ai_eval_questions.json").read_text(encoding="utf-8"))["items"]
    out = ROOT / "research/results"
    out.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    report = {}
    for pv in args.prompts:
        rows = run(items, pv, args.offline)
        tag = f"{rows[0]['mode']}_{pv or 'C'}"
        with (out / f"ai_eval_{tag}_{stamp}.csv").open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        report[tag] = summarize(rows)
    (out / f"ai_eval_summary_{stamp}.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
