# ChemVision private model pipeline (product1 spec)

No external LLM API is used. Every chemistry number in the data comes from the ChemVision engine.

| Step | Command | Output |
|---|---|---|
| 1. Build the SFT dataset (ko/vi/en) | `python ai/pipeline/build_dataset.py --per-kind 40` | `outputs/dataset/all.jsonl` (1,998 records, `cv-sft-2026.12.0`) |
| 2. Quality gate (§5.4) | `python ai/pipeline/validate_dataset.py ai/outputs/dataset/all.jsonl` | PASS/FAIL report |
| 3. Grouped 80/10/10 split | `python ai/pipeline/split.py ai/outputs/dataset/all.jsonl` | train/val/test + `*_chat.jsonl` |
| 4. Leakage check | `python ai/pipeline/validate_dataset.py --splits ai/outputs/dataset` | 0 shared groups and 0 shared questions |
| 5. QLoRA SFT (GPU ≥ 24 GB recommended) | `pip install -r ai/requirements-train.txt` then `python ai/training/train_qlora.py --config ai/configs/qlora_qwen3_8b.yaml` (`--dry-run` checks only) | adapter + `manifest.json` |
| 6. Serve with vLLM | `VLLM_API_KEY=... bash ai/serving/serve_vllm.sh` | OpenAI-compatible endpoint on :8001 |
| 7. Register / activate | `POST /api/v1/admin/models` (body = manifest), then `PATCH .../{id}` with `{"status":"active"}` | a rollback = activating an older version |
| 8. Benchmark (1,200 items) | `python ai/pipeline/benchmark.py` | `outputs/benchmark/benchmark.jsonl` (`cv-bench-2026.12.0`) |
| 9. Evaluate the 4 configurations | `LOCAL_LLM_BASE_URL=http://host:8001/v1 python ai/pipeline/evaluate.py` or the admin UI at `/admin/ai` | `outputs/eval/<time>/report.json`, reported per language |

## Status (2026-12-08)

**Done**
- Steps 1–4 and 8 are complete.
- The no-LLM system (engine + RAG) meets every target:
  - knowledge 100%
  - calculation 100%
  - relevance 100%
  - groundedness 100%
  - multilingual consistency 98.8%
  - out-of-domain handling 96.7–100%

**Not done**
- Steps 5–7 have not been run. This machine has a 6 GB GPU and no Qwen weights are downloaded.
- The `base`, `ft`, `ft_rag` and `ft_rag_engine` configurations are therefore reported as `not_run`, never estimated.

**Caveats**
- The scope-guard rules were extended after the first benchmark run surfaced failures. The out-of-domain score is therefore optimistic.
- Grading is lenient:
  - Numeric questions pass if the expected number appears in the answer.
  - Concept questions pass if a keyword appears in the answer.
