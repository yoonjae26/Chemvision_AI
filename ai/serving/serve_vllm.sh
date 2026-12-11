#!/usr/bin/env bash
# Private inference (spec §4): vLLM OpenAI-compatible server with the ChemVision LoRA adapter.
# The backend connects with LOCAL_LLM_BASE_URL=http://<host>:8001/v1 and LOCAL_LLM_MODEL=chemvision-qwen3.
# No request ever leaves the private network; no external LLM API is used.
set -euo pipefail
BASE_MODEL=${BASE_MODEL:-Qwen/Qwen3-8B}
ADAPTER=${ADAPTER:-ai/models/chemvision-qwen3-8b-sft-v1/adapter}
API_KEY=${VLLM_API_KEY:?set VLLM_API_KEY (shared secret with the backend LOCAL_LLM_API_KEY)}
exec vllm serve "$BASE_MODEL" \
  --host 0.0.0.0 --port "${PORT:-8001}" \
  --api-key "$API_KEY" \
  --enable-lora --lora-modules chemvision-qwen3="$ADAPTER" --max-lora-rank 32 \
  --max-model-len 8192 --gpu-memory-utilization 0.90 \
  --enable-prefix-caching \
  --reasoning-parser qwen3 \
  --served-model-name qwen3-base
