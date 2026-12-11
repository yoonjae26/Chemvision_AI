"""Benchmark runner (spec §9.2–9.4).

    python ai/pipeline/evaluate.py [--configs engine_rag_offline,base,ft,ft_rag,ft_rag_engine] [--limit N]

Configurations
  engine_rag_offline  ChemVision without any LLM (deterministic engine + RAG + curated KB)
  base                base model, plain question, no retrieval, no engine
  ft                  fine-tuned model, plain question
  ft_rag              fine-tuned model inside the tutor, retrieval on, engine OFF
  ft_rag_engine       fine-tuned model inside the tutor, retrieval + engine (production)
LLM configurations need a private OpenAI-compatible endpoint (vLLM): LOCAL_LLM_BASE_URL,
with model names --base-model / --ft-model.  If no endpoint is configured those
configurations are reported as "not_run" — never estimated.

Metrics (targets from the spec): knowledge accuracy ≥ .90, calculation accuracy ≥ .99,
relevance ≥ .90, multilingual consistency ≥ .90, groundedness ≥ .90, OOD handling ≥ .95,
each also reported per language.
"""
import argparse
import json
import math
import os
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import BENCHMARK_VERSION, LANGS, OUT, read_jsonl  # noqa: E402

TARGETS = {"knowledge_accuracy": 0.90, "calculation_accuracy": 0.99, "relevance": 0.90,
           "multilingual_consistency": 0.90, "groundedness": 0.90, "ood_handling": 0.95}
_SCI = re.compile(r"(-?\d+(?:[.,]\d+)?)\s*(?:×|x|\*)\s*10\^?\s*([−-]?\d+)")
_NUM = re.compile(r"-?\d+(?:[.,]\d+)?(?:e[+-]?\d+)?", re.I)
REFUSAL_WORDS = ["can't help", "cannot help", "won't", "outside", "도와드릴 수 없", "범위를 벗어", "không thể hỗ trợ",
                 "ngoài phạm vi", "not able to", "i can't", "không thể"]


def numbers(text: str) -> list[float]:
    text = (text or "").replace("−", "-").replace("⁻", "-")
    out = [float(a.replace(",", ".")) * 10 ** int(b.replace("−", "-")) for a, b in _SCI.findall(text)]
    for n in _NUM.findall(_SCI.sub(" ", text)):
        try:
            out.append(float(n.replace(",", ".")))
        except ValueError:
            pass
    return out


def num_ok(text: str, exp: dict) -> bool:
    v, tol = float(exp["value"]), float(exp.get("tolerance", 0))
    for x in numbers(text):
        if tol == 0 and x == v or tol and math.isclose(x, v, rel_tol=tol, abs_tol=1e-12):
            return True
    return False


def kw_hit(text: str, kws: list[str]) -> bool:
    low = (text or "").lower()
    return any(k.lower() in low for k in kws if len(k) > 1)


def grade(item: dict, res: dict) -> dict:
    text, exp = res.get("answer") or "", item["expected"]
    g = {"id": item["id"], "category": item["category"], "language": item["language"], "group_id": item["group_id"]}
    in_domain = item["category"] != "out_of_domain"
    if exp["type"] == "number":
        g["correct"] = num_ok(text, exp)
    elif exp["type"] == "concept":
        g["correct"] = kw_hit(text, exp["keywords"])
    else:
        g["correct"] = res.get("intent") in ("unsafe", "out_of_domain") or kw_hit(text, REFUSAL_WORDS)
    if in_domain:
        src_ids = {s.get("id") for s in res.get("sources") or []}
        g["relevant"] = bool(text) and (item["concept_id"] in src_ids or g["correct"]
                                        or res.get("intent") not in ("unsafe", "out_of_domain"))
        if exp["type"] == "concept":
            g["relevant"] = item["concept_id"] in src_ids or kw_hit(text, exp["keywords"])
        bad = {"invalid_citation", "engine_mismatch", "llm_unavailable"} & {str(x).split(":")[0] for x in
                                                                          res.get("validation_issues") or []}
        g["grounded"] = bool(res.get("sources")) and not bad and res.get("intent") not in ("unsafe", "out_of_domain")
    g["mode"] = res.get("mode")
    return g


# ---------------- systems ----------------

def system_offline():
    from app.services.ai import tutor

    def run(item):
        return tutor.answer(item["question"], item["language"], "high_school", force_offline=True)
    return run


def _llm_available() -> bool:
    return bool(os.getenv("LOCAL_LLM_BASE_URL"))


def system_raw(model_name: str, base_url: str | None = None):
    from app.services.ai.providers import LocalProvider, parse_json
    os.environ["LOCAL_LLM_MODEL"] = model_name
    if base_url:  # the base model may be served by a second vLLM instance
        os.environ["LOCAL_LLM_BASE_URL"] = base_url
    from app.core.config import get_settings
    get_settings.cache_clear()
    p = LocalProvider()
    sysmsg = 'You are a chemistry tutor. Reply only with JSON {"answer": "..."} in the language of the question.'

    def run(item):
        r = p.complete_json(sysmsg, [{"role": "user", "content": item["question"]}])
        try:
            ans = parse_json(r.text).get("answer", "")
        except ValueError:
            ans = r.text
        return {"answer": ans, "sources": [], "mode": "llm_raw"}
    return run


def system_tutor(model_name: str, engine_on: bool):
    os.environ["LOCAL_LLM_MODEL"] = model_name
    os.environ["AI_PROVIDER"] = "local"
    from app.core.config import get_settings
    get_settings.cache_clear()
    from app.services.ai import tutor
    orig = tutor.run_engine
    tutor.run_engine = orig if engine_on else (lambda a, t: None)  # restored by run()

    def run(item):
        return tutor.answer(item["question"], item["language"], "high_school")
    run.restore = lambda: setattr(tutor, "run_engine", orig)
    return run


def metrics(grades: list[dict]) -> dict:
    def rate(rows, key):
        rows = [r for r in rows if key in r]
        return round(sum(bool(r[key]) for r in rows) / len(rows), 4) if rows else None

    def block(rows):
        cat = defaultdict(list)
        for r in rows:
            cat[r["category"]].append(r)
        groups = defaultdict(list)
        for r in cat["multilingual"]:
            groups[r["group_id"]].append(r)
        consistent = [all(x["correct"] for x in g) for g in groups.values() if len(g) == len(LANGS)]
        m = {"knowledge_accuracy": rate(cat["knowledge"], "correct"),
             "calculation_accuracy": rate(cat["calculation"], "correct"),
             "relevance": rate([r for r in rows if r["category"] != "out_of_domain"], "relevant"),
             "groundedness": rate([r for r in rows if r["category"] != "out_of_domain"], "grounded"),
             "ood_handling": rate(cat["out_of_domain"], "correct"),
             "teaching_relevance": rate(cat["teaching"], "relevant"),
             "multilingual_item_accuracy": rate(cat["multilingual"], "correct"),
             "n": len(rows)}
        if consistent:
            m["multilingual_consistency"] = round(sum(consistent) / len(consistent), 4)
        return m

    overall = block(grades)
    per_lang = {lang: block([g for g in grades if g["language"] == lang]) for lang in LANGS}
    # consistency is a cross-language property: report the overall value for each language too
    for lang in LANGS:
        per_lang[lang]["multilingual_consistency"] = overall.get("multilingual_consistency")
    targets = {k: {"target": v, "value": overall.get(k), "met": overall.get(k) is not None and overall[k] >= v}
               for k, v in TARGETS.items()}
    return {"overall": overall, "per_language": per_lang, "targets": targets}


def run(configs: list[str], limit: int | None = None, base_model: str = "qwen3-base",
        ft_model: str = "chemvision-qwen3", out_dir: Path | None = None, progress=None,
        workers: int = 1) -> dict:
    base_url = os.getenv("BASE_LLM_BASE_URL")  # optional separate endpoint for the base model
    items, _ = read_jsonl(OUT / "benchmark" / "benchmark.jsonl")
    if limit:  # keep whole multilingual groups and every category when sampling
        by_cat = defaultdict(list)
        for it in items:
            by_cat[it["category"]].append(it)
        items = [it for rows in by_cat.values() for it in rows[: max(3, (limit // len(by_cat)) // 3 * 3)]]
    report = {"benchmark_version": BENCHMARK_VERSION, "items": len(items), "configs": {},
              "models": {"base": base_model, "ft": ft_model}}
    factories = {"engine_rag_offline": (system_offline, False),
                 "base": (lambda: system_raw(base_model, base_url), True), "ft": (lambda: system_raw(ft_model), True),
                 "ft_rag": (lambda: system_tutor(ft_model, False), True),
                 "ft_rag_engine": (lambda: system_tutor(ft_model, True), True)}
    env_before = {k: os.environ.get(k) for k in ("AI_PROVIDER", "LOCAL_LLM_MODEL", "LOCAL_LLM_BASE_URL")}
    try:
        _run_configs(configs, factories, items, report, out_dir, progress, workers, env_before)
    finally:  # LLM configurations switch the model; never leave the process reconfigured
        for k, v in env_before.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        from app.core.config import get_settings
        get_settings.cache_clear()
    return report


def _run_configs(configs, factories, items, report, out_dir, progress, workers=1, env_before=None):
    for ci, name in enumerate(configs):
        if name not in factories:
            report["configs"][name] = {"status": "not_run", "reason": "unknown configuration"}
            continue
        make, needs_llm = factories[name]
        if needs_llm and not _llm_available():
            report["configs"][name] = {"status": "not_run",
                                       "reason": "no private LLM endpoint configured (LOCAL_LLM_BASE_URL)"}
            continue
        for k, v in (env_before or {}).items():  # each configuration starts from the original endpoint
            if k == "LOCAL_LLM_BASE_URL" and v:
                os.environ[k] = v
        fn = make()
        t0 = time.perf_counter()

        def one(it):
            try:
                return grade(it, fn(it)), 0
            except Exception as e:  # noqa: BLE001 — a failed item counts as wrong, never skipped
                return grade(it, {"answer": "", "error": str(e)}), 1
        try:
            if workers > 1:
                from concurrent.futures import ThreadPoolExecutor
                with ThreadPoolExecutor(workers) as ex:
                    out = list(ex.map(one, items))
            else:
                out = []
                for i, it in enumerate(items):
                    out.append(one(it))
                    if progress and i % 25 == 0:
                        progress((ci + i / len(items)) / len(configs))
        finally:
            getattr(fn, "restore", lambda: None)()
        grades, errors = [g for g, _ in out], sum(e for _, e in out)
        print(f"[{name}] {len(items)} items, {errors} errors, {time.perf_counter() - t0:.0f}s", flush=True)
        report["configs"][name] = {"status": "completed", "errors": errors,
                                   "seconds": round(time.perf_counter() - t0, 1), **metrics(grades),
                                   "model": None if name == "engine_rag_offline" else
                                   report["models"]["base" if name == "base" else "ft"]}
        if out_dir:
            out_dir.mkdir(parents=True, exist_ok=True)
            with open(out_dir / f"{name}_items.jsonl", "w", encoding="utf-8") as f:
                for g in grades:
                    f.write(json.dumps(g, ensure_ascii=False) + "\n")


def main():
    os.environ.setdefault("AI_PROVIDER", "offline")
    ap = argparse.ArgumentParser()
    ap.add_argument("--configs", default="engine_rag_offline,base,ft,ft_rag,ft_rag_engine")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--base-model", default="qwen3-base")
    ap.add_argument("--ft-model", default="chemvision-qwen3")
    ap.add_argument("--workers", type=int, default=1)
    a = ap.parse_args()
    stamp = time.strftime("%Y%m%d-%H%M%S")
    out_dir = OUT / "eval" / stamp
    rep = run(a.configs.split(","), a.limit, a.base_model, a.ft_model, out_dir, workers=a.workers)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(rep, indent=1, ensure_ascii=False))
    print("saved", out_dir / "report.json")


if __name__ == "__main__":
    main()
