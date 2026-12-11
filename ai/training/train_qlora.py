"""QLoRA supervised fine-tuning (spec §6) with Transformers + PEFT + TRL + bitsandbytes.

    pip install -r ai/requirements-train.txt
    python ai/training/train_qlora.py --config ai/configs/qlora_qwen3_8b.yaml [--dry-run]

--dry-run checks the config, the dataset files and the GPU without downloading weights.
After training, the adapter, the resolved config, the dataset version and a manifest are
written to output_dir; register the model with
    POST /api/v1/admin/models   (body = output_dir/manifest.json)
"""
import argparse
import hashlib
import json
import math
import os
import sys
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def preflight(cfg: dict) -> dict:
    report = {"config": cfg["run_name"], "problems": []}
    bm = Path(cfg["base_model"])
    if bm.is_absolute() or cfg["base_model"].startswith(("/", ".")):
        missing = [f for f in ("config.json", "tokenizer_config.json") if not (bm / f).exists()]
        if not bm.exists() or missing or not list(bm.glob("*.safetensors")):
            report["problems"].append(f"base model folder incomplete: {bm} (missing {missing or 'safetensors'})")
    for k in ("train_file", "eval_file"):
        p = ROOT / cfg[k]
        if not p.exists():
            report["problems"].append(f"missing {k}: {p} (run build_dataset.py and split.py)")
        else:
            report[k] = {"path": str(p), "lines": sum(1 for _ in open(p, encoding="utf-8")), "sha256": sha256(p)}
    try:
        import torch
        if torch.cuda.is_available():
            props = torch.cuda.get_device_properties(0)
            gb = props.total_memory / 2**30
            report["gpu"] = {"name": props.name, "vram_gb": round(gb, 1), "bf16": torch.cuda.is_bf16_supported()}
            need = 48 if "32B" in cfg["base_model"] else 20 if "14B" in cfg["base_model"] else 10
            if gb < need:
                report["problems"].append(f"GPU has {gb:.1f} GB VRAM; {cfg['base_model']} QLoRA needs ≥{need} GB")
        else:
            report["problems"].append("no CUDA GPU available")
    except ImportError:
        report["problems"].append("torch is not installed (pip install -r ai/requirements-train.txt)")
    return report


def train(cfg: dict):
    import torch
    from datasets import load_dataset
    from peft import LoraConfig
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    from trl import SFTConfig, SFTTrainer

    q, lc, tc = cfg["quantization"], cfg["lora"], cfg["training"]
    import os
    rank, world = int(os.environ.get("LOCAL_RANK", 0)), int(os.environ.get("WORLD_SIZE", 1))
    accum = max(1, tc["gradient_accumulation_steps"] // world)   # keep the effective batch size
    bnb = BitsAndBytesConfig(load_in_4bit=q["load_in_4bit"], bnb_4bit_quant_type=q["bnb_4bit_quant_type"],
                             bnb_4bit_use_double_quant=q["bnb_4bit_use_double_quant"],
                             bnb_4bit_compute_dtype=getattr(torch, q["bnb_4bit_compute_dtype"]))
    tok = AutoTokenizer.from_pretrained(cfg["base_model"], revision=cfg["base_revision"])
    model = AutoModelForCausalLM.from_pretrained(cfg["base_model"], revision=cfg["base_revision"],
                                                 quantization_config=bnb, torch_dtype=torch.bfloat16,
                                                 attn_implementation="sdpa", device_map={"": rank})
    data = load_dataset("json", data_files={"train": str(ROOT / cfg["train_file"]),
                                            "eval": str(ROOT / cfg["eval_file"])})
    # Prompt/completion form: loss only on the assistant answer (Qwen3's chat template has no
    # {% generation %} markers, so TRL's assistant_only_loss cannot be used).
    def to_pc(ex):
        msgs = ex["messages"]
        k = max(i for i, m in enumerate(msgs) if m["role"] == "assistant")
        return {"prompt": msgs[:k], "completion": [msgs[k]]}
    data = data.map(to_pc, remove_columns=data["train"].column_names)
    steps = math.ceil(len(data["train"]) / (tc["per_device_train_batch_size"] * accum * world))
    warmup = max(1, round(steps * tc["num_train_epochs"] * tc.get("warmup_ratio", 0.03)))
    peft_cfg = LoraConfig(r=lc["r"], lora_alpha=lc["lora_alpha"], lora_dropout=lc["lora_dropout"], bias=lc["bias"],
                          target_modules=lc["target_modules"], task_type="CAUSAL_LM")
    out = ROOT / cfg["output_dir"]
    args = SFTConfig(output_dir=str(out), run_name=cfg["run_name"], learning_rate=tc["learning_rate"],
                     num_train_epochs=tc["num_train_epochs"], max_length=tc["max_seq_length"],
                     per_device_train_batch_size=tc["per_device_train_batch_size"],
                     gradient_accumulation_steps=accum, ddp_find_unused_parameters=False,
                     gradient_checkpointing_kwargs={"use_reentrant": False},
                     lr_scheduler_type=tc["lr_scheduler_type"], warmup_steps=warmup, bf16=tc["bf16"],
                     gradient_checkpointing=tc["gradient_checkpointing"], logging_steps=tc["logging_steps"],
                     eval_strategy=tc["eval_strategy"], eval_steps=tc["eval_steps"], save_steps=tc["save_steps"],
                     save_total_limit=tc["save_total_limit"], seed=tc["seed"],
                     load_best_model_at_end=tc.get("load_best_model_at_end", False), metric_for_best_model="eval_loss",
                     completion_only_loss=True, report_to=[])
    trainer = SFTTrainer(model=model, args=args, train_dataset=data["train"], eval_dataset=data["eval"],
                         processing_class=tok, peft_config=peft_cfg)
    t0 = time.time()
    result = trainer.train()
    metrics = {**result.metrics, **trainer.evaluate(), "wall_clock_s": round(time.time() - t0)}
    trainer.save_model(str(out / "adapter"))
    tok.save_pretrained(str(out / "adapter"))
    return out, metrics


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(ROOT / "ai/configs/qlora_qwen3_8b.yaml"))
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    cfg = yaml.safe_load(open(a.config, encoding="utf-8"))
    rep = preflight(cfg)
    print(json.dumps(rep, indent=1, ensure_ascii=False))
    if a.dry_run:
        sys.exit(0 if not rep["problems"] else 2)
    if rep["problems"]:
        sys.exit("preflight failed — fix the problems above (or use --dry-run to only check)")
    out, metrics = train(cfg)
    if int(os.environ.get("RANK", 0)) != 0:
        return
    manifest = {"name": cfg["run_name"], "base_model": cfg["base_model"], "base_revision": cfg["base_revision"],
                "adapter_path": str(out / "adapter"), "adapter_version": "1", "dataset_version": cfg["dataset_version"],
                "training_config": cfg, "notes": json.dumps({"metrics": metrics, "data": rep}, default=str)[:4000]}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1, default=str), encoding="utf-8")
    print("saved", out / "manifest.json")


if __name__ == "__main__":
    main()
