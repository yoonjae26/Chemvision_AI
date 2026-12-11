#!/usr/bin/env bash
# Untuned Qwen3-32B (FP8 on the fly) for the "base" benchmark configuration. GPU 1, port 8002.
set -euo pipefail
export CUDA_VISIBLE_DEVICES=${CUDA_VISIBLE_DEVICES:-1}
API_KEY=${VLLM_API_KEY:?set VLLM_API_KEY}
exec vllm serve "${BASE_MODEL:-Qwen/Qwen3-32B}" --quantization fp8   --host 127.0.0.1 --port "${PORT:-8002}" --api-key "$API_KEY" --served-model-name qwen3-base   --max-model-len 8192 --gpu-memory-utilization "${GPU_UTIL:-0.85}" --enable-prefix-caching --reasoning-parser qwen3
