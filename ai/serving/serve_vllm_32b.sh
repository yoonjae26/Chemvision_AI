#!/usr/bin/env bash
# Serve the merged FP8 ChemVision Qwen3-32B on GPU 0.  Backend: LOCAL_LLM_BASE_URL=http://<host>:8001/v1
set -euo pipefail
export CUDA_VISIBLE_DEVICES=${CUDA_VISIBLE_DEVICES:-0}
MODEL=${MODEL:-ai/models/chemvision-qwen3-32b-v1-fp8}
API_KEY=${VLLM_API_KEY:?set VLLM_API_KEY (same value as backend LOCAL_LLM_API_KEY)}
exec vllm serve "$MODEL" \
  --host "${HOST:-127.0.0.1}" --port "${PORT:-8001}" --api-key "$API_KEY" \
  --served-model-name chemvision-qwen3 \
  --max-model-len 8192 --gpu-memory-utilization "${GPU_UTIL:-0.85}" \
  --enable-prefix-caching --reasoning-parser qwen3
