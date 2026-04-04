"""Full fine-tuning script for Mixtral-8x7B (46.7B params) on medical data.

Requires: 8x A100 80GB GPUs with DeepSpeed ZeRO Stage 3.
Estimated training time: 3-5 days on 2-3M examples.
Estimated cost: $2,500-6,000 on RunPod.

NOT for local Mac execution. NOT for single-GPU setups.
"""

import os
from pathlib import Path

# ── Configuration ──────────────────────────────────────────────────────────
# Modify directly — no argparse for clarity and reproducibility.

CONFIG = {
    # Model
    "base_model": "/workspace/models/mixtral-8x7b-v0.1",
    "model_id": "mistralai/Mixtral-8x7B-v0.1",  # HuggingFace repo ID
    "dataset_path": "/workspace/data/processed",
    "output_dir": "/workspace/checkpoints/medcore-v2",

    # Full fine-tuning — NO LoRA, ALL parameters trained
    # Mixtral-8x7B: 46.7B total params, 12.9B active per token (sparse MoE)
    "training_mode": "full",  # "full" | "qlora" — set to "full" for production

    # Training hyperparameters (tuned for 2-3M examples on 8xA100)
    "num_epochs": 2,  # 2 epochs over 2-3M examples = sufficient for full FT
    "per_device_batch_size": 1,  # Per-GPU batch size (limited by 80GB VRAM)
    "gradient_accumulation_steps": 16,  # Effective batch = 1 * 16 * 8 GPUs = 128
    "learning_rate": 5e-6,  # Lower LR for full FT (vs 2e-4 for LoRA)
    "lr_scheduler": "cosine",
    "warmup_ratio": 0.03,
    "weight_decay": 0.1,
    "max_grad_norm": 1.0,
    "max_seq_length": 4096,

    # Precision
    "bf16": True,
    "tf32": True,
    "flash_attention": True,

    # Checkpointing — critical for multi-day runs
    "save_steps": 1000,
    "eval_steps": 1000,
    "save_total_limit": 5,
    "logging_steps": 25,

    # DeepSpeed
    "deepspeed_config": "ds_config_zero3.json",

    # W&B
    "wandb_project": "medcore-ai",
    "wandb_run_name": "mixtral-8x7b-medical-full-ft-v2",

    # Data
    "num_workers": 8,  # DataLoader workers per process
    "dataset_streaming": False,  # Set True if dataset doesn't fit in RAM
}

# ── DeepSpeed ZeRO-3 config (written to file at runtime) ──────────────────

DEEPSPEED_CONFIG = {
    "bf16": {"enabled": True},
    "zero_optimization": {
        "stage": 3,
        "offload_optimizer": {
            "device": "cpu",
            "pin_memory": True,
        },
        "offload_param": {
            "device": "none",  # Keep params on GPU for speed; set "cpu" if OOM
        },
        "overlap_comm": True,
        "contiguous_gradients": True,
        "sub_group_size": 1e9,
        "reduce_bucket_size": "auto",
        "stage3_prefetch_bucket_size": "auto",
        "stage3_param_persistence_threshold": "auto",
        "stage3_max_live_parameters": 1e9,
        "stage3_max_reuse_distance": 1e9,
        "stage3_gather_16bit_weights_on_model_save": True,
    },
    "gradient_accumulation_steps": CONFIG["gradient_accumulation_steps"],
    "gradient_clipping": CONFIG["max_grad_norm"],
    "steps_per_print": CONFIG["logging_steps"],
    "train_batch_size": "auto",
    "train_micro_batch_size_per_gpu": CONFIG["per_device_batch_size"],
    "wall_clock_breakdown": False,
}


def write_deepspeed_config(path: str) -> None:
    """Write DeepSpeed config to JSON file."""
    import json
    with open(path, "w") as f:
        json.dump(DEEPSPEED_CONFIG, f, indent=2)
    print(f"DeepSpeed config written to {path}")


def main():
    import json
    import torch
    from datasets import load_dataset
    from transformers import (
        AutoModelForCausalLM,
        AutoTokenizer,
        TrainingArguments,
    )
    from trl import SFTTrainer

    print("=" * 70)
    print("MedCore AI — Mixtral-8x7B Full Fine-Tuning")
    print("=" * 70)

    # GPU info
    num_gpus = torch.cuda.device_count()
    print(f"GPUs available: {num_gpus}")
    for i in range(num_gpus):
        props = torch.cuda.get_device_properties(i)
        print(f"  GPU {i}: {props.name} ({props.total_mem / 1e9:.1f} GB)")
    print(f"Base model: {CONFIG['base_model']}")
    print(f"Training mode: {CONFIG['training_mode'].upper()}")
    print(f"Effective batch size: {CONFIG['per_device_batch_size']} * {CONFIG['gradient_accumulation_steps']} * {num_gpus} = {CONFIG['per_device_batch_size'] * CONFIG['gradient_accumulation_steps'] * num_gpus}")

    if num_gpus < 8:
        print(f"\nWARNING: Full fine-tuning Mixtral-8x7B requires 8x A100 80GB.")
        print(f"Detected only {num_gpus} GPU(s). Training may OOM or be extremely slow.")
        print(f"Consider using QLoRA mode or adding more GPUs.\n")

    # Write DeepSpeed config
    ds_config_path = str(Path(CONFIG["output_dir"]).parent / CONFIG["deepspeed_config"])
    Path(ds_config_path).parent.mkdir(parents=True, exist_ok=True)
    write_deepspeed_config(ds_config_path)

    # W&B
    if os.environ.get("WANDB_API_KEY"):
        import wandb
        wandb.init(project=CONFIG["wandb_project"], name=CONFIG["wandb_run_name"], config=CONFIG)

    # Load tokenizer
    print("\nLoading tokenizer...")
    tokenizer = AutoTokenizer.from_pretrained(CONFIG["base_model"])
    tokenizer.pad_token = tokenizer.eos_token
    tokenizer.padding_side = "right"

    # Load model — full precision for full fine-tuning
    print("Loading Mixtral-8x7B (this will take several minutes)...")
    model = AutoModelForCausalLM.from_pretrained(
        CONFIG["base_model"],
        torch_dtype=torch.bfloat16,
        attn_implementation="flash_attention_2" if CONFIG["flash_attention"] else "eager",
        # No device_map — DeepSpeed handles sharding
        # No quantization — full precision training
    )
    model.config.use_cache = False  # Required for gradient checkpointing

    total_params = sum(p.numel() for p in model.parameters())
    trainable_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
    print(f"Total parameters: {total_params / 1e9:.2f}B")
    print(f"Trainable parameters: {trainable_params / 1e9:.2f}B ({trainable_params / total_params * 100:.1f}%)")

    # Load dataset
    print("\nLoading dataset...")
    dataset = load_dataset("json", data_files={
        "train": str(Path(CONFIG["dataset_path"]) / "train.jsonl"),
        "validation": str(Path(CONFIG["dataset_path"]) / "val.jsonl"),
    })
    print(f"Train: {len(dataset['train']):,} examples")
    print(f"Val: {len(dataset['validation']):,} examples")

    steps_per_epoch = len(dataset["train"]) // (
        CONFIG["per_device_batch_size"] * CONFIG["gradient_accumulation_steps"] * max(num_gpus, 1)
    )
    total_steps = steps_per_epoch * CONFIG["num_epochs"]
    print(f"Steps per epoch: ~{steps_per_epoch:,}")
    print(f"Total training steps: ~{total_steps:,}")
    est_hours = total_steps * 4.5 / 3600  # ~4.5 sec/step on 8xA100
    print(f"Estimated training time: ~{est_hours:.0f} hours ({est_hours / 24:.1f} days)")

    # Training arguments
    output_dir = CONFIG["output_dir"]
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    training_args = TrainingArguments(
        output_dir=output_dir,
        num_train_epochs=CONFIG["num_epochs"],
        per_device_train_batch_size=CONFIG["per_device_batch_size"],
        per_device_eval_batch_size=CONFIG["per_device_batch_size"],
        gradient_accumulation_steps=CONFIG["gradient_accumulation_steps"],
        learning_rate=CONFIG["learning_rate"],
        lr_scheduler_type=CONFIG["lr_scheduler"],
        warmup_ratio=CONFIG["warmup_ratio"],
        weight_decay=CONFIG["weight_decay"],
        max_grad_norm=CONFIG["max_grad_norm"],
        bf16=CONFIG["bf16"],
        tf32=CONFIG["tf32"],
        save_steps=CONFIG["save_steps"],
        eval_steps=CONFIG["eval_steps"],
        eval_strategy="steps",
        save_total_limit=CONFIG["save_total_limit"],
        logging_steps=CONFIG["logging_steps"],
        report_to="wandb" if os.environ.get("WANDB_API_KEY") else "none",
        run_name=CONFIG["wandb_run_name"],
        gradient_checkpointing=True,
        gradient_checkpointing_kwargs={"use_reentrant": False},
        optim="adamw_torch",  # Full precision optimizer for full FT
        dataloader_num_workers=CONFIG["num_workers"],
        dataloader_pin_memory=True,
        group_by_length=True,
        deepspeed=ds_config_path,
        ddp_find_unused_parameters=False,
        save_on_each_node=False,  # Only save on rank 0
        load_best_model_at_end=False,  # Too expensive to reload 46.7B at end
    )

    # Check for checkpoint resumption
    resume_from = None
    checkpoints = sorted(Path(output_dir).glob("checkpoint-*")) if Path(output_dir).exists() else []
    if checkpoints:
        resume_from = str(checkpoints[-1])
        print(f"\nResuming from checkpoint: {resume_from}")

    # Trainer
    trainer = SFTTrainer(
        model=model,
        tokenizer=tokenizer,
        train_dataset=dataset["train"],
        eval_dataset=dataset["validation"],
        dataset_text_field="text",
        max_seq_length=CONFIG["max_seq_length"],
        args=training_args,
    )

    # Train
    print("\n" + "=" * 70)
    print("Starting full fine-tuning...")
    print("=" * 70)
    trainer.train(resume_from_checkpoint=resume_from)

    # Save final model
    print("\nSaving final model...")
    trainer.save_model(output_dir)
    tokenizer.save_pretrained(output_dir)
    print(f"Model saved to {output_dir}")

    # Verify save
    total_size = sum(f.stat().st_size for f in Path(output_dir).glob("**/*") if f.is_file())
    print(f"Model size on disk: {total_size / 1e9:.2f} GB")

    print("\n" + "=" * 70)
    print("Training complete!")
    print(f"Model saved to: {output_dir}")
    print(f"Run evaluation: python evaluation/run_benchmarks.py --model-path {output_dir}")
    print("=" * 70)


if __name__ == "__main__":
    main()
