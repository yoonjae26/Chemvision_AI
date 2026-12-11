"""Build the SFT dataset (spec §5.2) → ai/outputs/dataset/all.jsonl

    python ai/pipeline/build_dataset.py [--per-kind 60] [--seed 7]

Every record follows the §5.3 schema. Calculation answers come from the engine and
carry the tool call that reproduces them (expected_answer.tool_call), so the
validator can recompute every number.
"""
import argparse
import random
import sys
from pathlib import Path

import os  # noqa: E402
os.environ.setdefault("AI_PROVIDER", "offline")
sys.path.insert(0, str(Path(__file__).parent))
from common import DATASET_VERSION, OUT, SYSTEM, sid, write_jsonl  # noqa: E402
from generators import calc_groups, knowledge_groups, safety_groups  # noqa: E402

# Training grids are disjoint from the benchmark grids (benchmark.py) to avoid leakage.
TRAIN_MASS = [2, 4, 5, 8, 10, 12, 16, 20, 25, 32, 40, 50, 64, 80, 100, 120, 150, 200]
TRAIN_MOLES = [0.1, 0.2, 0.25, 0.4, 0.5, 0.75, 1, 1.5, 2, 2.5, 3, 4, 5]
TRAIN_VOL = [0.1, 0.2, 0.25, 0.5, 1, 2]
REF_KB = {"source": "ChemVision knowledge base (educational_content/knowledge_base.json)",
          "basis": "OpenStax Chemistry 2e", "url": "https://openstax.org/details/books/chemistry-2e"}
REF_ENGINE = {"source": "ChemVision Chemistry Engine", "basis": "IUPAC CIAAW 2021 conventional atomic weights",
              "url": "https://iupac.qmul.ac.uk/AtWt/"}


def records(groups: list[dict], category: str | None = None):
    for g in groups:
        cat = g.get("category") or category
        for lang, pairs in g["per_lang"].items():
            for i, (q, a) in enumerate(pairs):
                exp = {"text": a}
                if g.get("tool_call"):
                    exp.update(tool_call=g["tool_call"], result=g["result"])
                if g.get("keywords"):
                    exp["keywords"] = g["keywords"].get(lang, [])
                yield {
                    "sample_id": sid(g["group"], lang, i), "concept_id": g["concept_id"], "category": cat,
                    "subcategory": g["subcategory"], "language": lang,
                    "education_level": g.get("education_level", "high_school"), "difficulty": g["difficulty"],
                    "messages": [{"role": "system", "content": SYSTEM[lang]}, {"role": "user", "content": q},
                                 {"role": "assistant", "content": a}],
                    "expected_answer": exp,
                    "reference": REF_ENGINE if g.get("tool_call") else REF_KB,
                    "source_license": "CC BY 4.0 (OpenStax-derived) / engine-generated",
                    "quality": {"verified_by": "engine" if g.get("tool_call") else "curated_kb",
                                "review_status": "auto_verified" if g.get("tool_call") else "expert_curated"},
                    "dataset_version": DATASET_VERSION,
                    "group_id": g["group"],
                }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-kind", type=int, default=60)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", default=str(OUT / "dataset" / "all.jsonl"))
    a = ap.parse_args()
    rng = random.Random(a.seed)
    groups = calc_groups(rng, a.per_kind, TRAIN_MASS, TRAIN_MOLES, TRAIN_VOL)
    seen, uniq = set(), []
    for g in groups:  # the same random problem can be drawn twice
        if g["group"] not in seen:
            seen.add(g["group"])
            uniq.append(g)
    rows = list(records(uniq, "calculation")) + list(records(knowledge_groups())) + list(records(safety_groups()))
    n = write_jsonl(Path(a.out), rows)
    print(f"wrote {n} records ({len(uniq)} calculation groups) -> {a.out}  [{DATASET_VERSION}]")


if __name__ == "__main__":
    main()
