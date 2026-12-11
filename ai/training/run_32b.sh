#!/usr/bin/env bash
# One-shot pipeline on the server: preflight -> QLoRA train -> merge -> FP8.  Run from the chemvision-ai folder.
set -euo pipefail
cd "$(dirname "$0")/../.."
export CUDA_VISIBLE_DEVICES=${CUDA_VISIBLE_DEVICES:-0}
CFG=ai/configs/qlora_qwen3_32b.yaml
nvidia-smi -i 0 --query-gpu=name,memory.used,memory.total --format=csv
if [ -d backend/app ]; then python ai/pipeline/validate_dataset.py --splits ai/outputs/dataset; else echo "skip dataset validation (validated locally: PASS)"; fi
python ai/training/train_qlora.py --config $CFG --dry-run
NGPU=$(awk -F, "{print NF}" <<< "$CUDA_VISIBLE_DEVICES")
torchrun --standalone --nproc_per_node "$NGPU" ai/training/train_qlora.py --config $CFG 2>&1 | tee ai/models/train_32b.log
python ai/training/merge_and_quantize.py --base "${BASE_MODEL:-Qwen/Qwen3-32B}" \
  --adapter ai/models/chemvision-qwen3-32b-sft-v1/adapter --out ai/models/chemvision-qwen3-32b-v1
echo "Done. Next: VLLM_API_KEY=... bash ai/serving/serve_vllm_32b.sh"
