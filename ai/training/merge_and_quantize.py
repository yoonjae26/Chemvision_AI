"""Merge the LoRA adapter into the bf16 base, then quantize to FP8 for vLLM.

    python ai/training/merge_and_quantize.py --base Qwen/Qwen3-32B \
        --adapter ai/models/chemvision-qwen3-32b-sft-v1/adapter \
        --out ai/models/chemvision-qwen3-32b-v1 [--skip-fp8]

Writes <out>-bf16 (merged, ~65 GB) and <out>-fp8 (~33 GB, FP8 dynamic, served by vLLM on Hopper-class GPUs).
The adapter is merged into the *bf16* base, never into the 4-bit training copy.
"""
import argparse
import json
import shutil
from pathlib import Path


def merge(base: str, adapter: str, out: Path):
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer
    model = AutoModelForCausalLM.from_pretrained(base, torch_dtype=torch.bfloat16, device_map="auto")
    model = PeftModel.from_pretrained(model, adapter).merge_and_unload()
    model.save_pretrained(out, safe_serialization=True, max_shard_size="5GB")
    AutoTokenizer.from_pretrained(adapter).save_pretrained(out)
    for f in ("generation_config.json",):
        if (Path(base) / f).exists():
            shutil.copy(Path(base) / f, out / f)
    print("merged ->", out)


def fp8(src: Path, out: Path):
    # FP8 dynamic quantization needs no calibration data (llm-compressor).
    from llmcompressor import oneshot
    from llmcompressor.modifiers.quantization import QuantizationModifier
    from transformers import AutoModelForCausalLM, AutoTokenizer
    model = AutoModelForCausalLM.from_pretrained(src, torch_dtype="auto", device_map="auto")
    tok = AutoTokenizer.from_pretrained(src)
    oneshot(model=model, recipe=QuantizationModifier(targets="Linear", scheme="FP8_DYNAMIC", ignore=["lm_head"]))
    model.save_pretrained(out, save_compressed=True)
    tok.save_pretrained(out)
    print("fp8 ->", out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--adapter", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--skip-fp8", action="store_true")
    a = ap.parse_args()
    bf16, q = Path(a.out + "-bf16"), Path(a.out + "-fp8")
    for p in (bf16, q):
        if p.exists() and any(p.iterdir()):
            raise SystemExit(f"{p} already exists; refusing to overwrite (pick another --out)")
    merge(a.base, a.adapter, bf16)
    if not a.skip_fp8:
        fp8(bf16, q)
    manifest = Path(a.adapter).parent / "manifest.json"
    if manifest.exists():
        m = json.loads(manifest.read_text(encoding="utf-8"))
        m.update({"merged_path": str(bf16), "serving_path": str(bf16 if a.skip_fp8 else q),
                  "quantization": "none" if a.skip_fp8 else "fp8_dynamic"})
        manifest.write_text(json.dumps(m, indent=1, default=str), encoding="utf-8")
        print("manifest updated:", manifest)


if __name__ == "__main__":
    main()
