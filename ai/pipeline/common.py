"""Shared helpers for the ChemVision model pipeline (dataset, validation, split, benchmark, eval).

All chemistry answers in the training data and the benchmark are produced by the
deterministic ChemVision engine (backend/app/services/chemistry), never written by hand
or by another LLM, so the numbers are verifiable and the data can be regenerated.
"""
import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
AI = ROOT / "ai"
OUT = AI / "outputs"
for p in (str(BACKEND), str(ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)
# scripts set AI_PROVIDER=offline themselves; importing this module never changes server config

LANGS = ("ko", "vi", "en")
DATASET_VERSION = "cv-sft-2026.12.0"
BENCHMARK_VERSION = "cv-bench-2026.12.0"
SCHEMA_FIELDS = ("sample_id", "concept_id", "category", "subcategory", "language", "education_level", "difficulty",
                 "messages", "expected_answer", "reference", "source_license", "quality", "dataset_version")
SYSTEM = {
    "en": "You are ChemVision, a careful chemistry tutor. Use verified data, show steps, state uncertainty.",
    "ko": "당신은 ChemVision, 신중한 화학 튜터입니다. 검증된 데이터를 사용하고 풀이 과정을 보여 주며 불확실성을 밝히세요.",
    "vi": "Bạn là ChemVision, gia sư hóa học cẩn thận. Dùng dữ liệu đã kiểm chứng, trình bày các bước, nêu rõ điều chưa chắc chắn.",
}


def sid(*parts) -> str:
    return hashlib.sha1("|".join(map(str, parts)).encode()).hexdigest()[:16]


def norm_q(text: str) -> str:
    return " ".join(text.lower().split())


def write_jsonl(path: Path, rows) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
            n += 1
    return n


def read_jsonl(path: Path) -> tuple[list[dict], list[tuple[int, str]]]:
    rows, bad = [], []
    with open(path, encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as e:
                bad.append((i, str(e)))
    return rows, bad
