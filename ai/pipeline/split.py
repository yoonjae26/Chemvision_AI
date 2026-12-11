"""Grouped 80/10/10 split (spec §5.5).

    python ai/pipeline/split.py ai/outputs/dataset/all.jsonl

The unit of splitting is the equivalence group (all languages and paraphrases of one
problem, which also share one concept and one source).  Groups are assigned per
concept (stratified) so every split covers every concept, but no group — and so no
translation or paraphrase of a test question — is ever in two splits.
Also writes chat-format files for TRL (train_chat.jsonl / val_chat.jsonl).
"""
import argparse
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import read_jsonl, write_jsonl  # noqa: E402


def split(rows: list[dict], seed: int = 13, ratios=(0.8, 0.1, 0.1)) -> dict[str, list[dict]]:
    groups = defaultdict(list)
    for r in rows:
        groups[r["group_id"]].append(r)
    by_concept = defaultdict(list)
    for g, rs in groups.items():
        by_concept[(rs[0]["concept_id"], rs[0]["category"])].append(g)
    rng = random.Random(seed)
    out = {"train": [], "val": [], "test": []}
    for key in sorted(by_concept):
        gs = sorted(by_concept[key])
        rng.shuffle(gs)
        n = len(gs)
        n_val = round(n * ratios[1]) if n >= 10 else (1 if n >= 4 else 0)
        n_test = round(n * ratios[2]) if n >= 10 else (1 if n >= 3 else 0)
        for i, g in enumerate(gs):
            part = "test" if i < n_test else "val" if i < n_test + n_val else "train"
            out[part] += groups[g]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--seed", type=int, default=13)
    a = ap.parse_args()
    rows, bad = read_jsonl(Path(a.path))
    if bad:
        sys.exit(f"invalid JSONL lines: {bad[:5]}")
    parts = split(rows, a.seed)
    d = Path(a.path).parent
    stats = {}
    for name, rs in parts.items():
        write_jsonl(d / f"{name}.jsonl", rs)
        if name != "test":
            write_jsonl(d / f"{name}_chat.jsonl", ({"messages": r["messages"]} for r in rs))
        stats[name] = {"records": len(rs), "share": round(len(rs) / len(rows), 3),
                       "languages": dict(Counter(r["language"] for r in rs)),
                       "concepts": len({r["concept_id"] for r in rs})}
    (d / "split_stats.json").write_text(json.dumps(stats, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(stats, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
