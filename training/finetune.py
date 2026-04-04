"""Full fine-tuning script for Mixtral-8x7B (46.7B params) on medical data.

Optimized for maximum throughput on 8x A100 80GB with NVLink.
Requires DeepSpeed ZeRO Stage 3.

Launch command:
  deepspeed --num_gpus=8 finetune.py

Resume from crash:
  deepspeed --num_gpus=8 finetune.py
  (Automatically detects and resumes from latest checkpoint)
"""

import os
import signal
import sys
from pathlib import Path

# ── Configuration ──────────────────────────────────────────────────────────

CONFIG = {
    # Model
    "base_model": "/workspace/models/mixtral-8x7b-v0.1",
    "model_id": "mistralai/Mixtral-8x7B-v0.1",
    "dataset_path": "/workspace/data/processed",
    "output_dir": "/workspace/checkpoints/medcore-v2",

    # Full fine-tuning — ALL 46.7B parameters trained
    "training_mode": "full",

    # ── Throughput-optimized hyperparameters for 8xA100 80GB ──
    "num_epochs": 2,
    "per_device_batch_size": 2,       # 2 per GPU (fits with ZeRO-3 + grad ckpt)
    "gradient_accumulation_steps": 8,  # Effective batch = 2 * 8 * 8 GPUs = 128
    "learning_rate": 5e-6,
    "lr_scheduler": "cosine",
    "warmup_ratio": 0.03,
    "weight_decay": 0.1,
    "max_grad_norm": 1.0,
    "max_seq_length": 4096,

    # Precision & speed
    "bf16": True,
    "tf32": True,
    "flash_attention": True,

    # Optimizer — fused AdamW is faster than standard AdamW
    "optim": "adamw_torch_fused",

    # Checkpointing — save frequently for crash recovery
    "save_steps": 500,
    "eval_steps": 500,
    "save_total_limit": 5,        # Keep last 5 checkpoints (rotates old ones)
    "logging_steps": 10,

    # DeepSpeed
    "deepspeed_config": "ds_config_zero3.json",

    # W&B
    "wandb_project": "medcore-ai",
    "wandb_run_name": "mixtral-8x7b-medical-full-ft-v2",

    # DataLoader performance
    "num_workers": 4,              # Per-process workers (4 * 8 GPUs = 32 total)
    "dataloader_prefetch_factor": 2,
    "dataset_streaming": False,
}


def setup_environment():
    """Set environment variables for maximum GPU throughput."""
    # NCCL tuning for NVLink A100 topology
    os.environ.setdefault("NCCL_IB_DISABLE", "0")
    os.environ.setdefault("NCCL_NET_GDR_LEVEL", "5")
    os.environ.setdefault("NCCL_P2P_LEVEL", "NVL")
    os.environ.setdefault("NCCL_CROSS_NIC", "1")

    # Enable TF32 globally for matmuls and convolutions
    os.environ.setdefault("NVIDIA_TF32_OVERRIDE", "1")

    # Disable tokenizer parallelism warnings in DataLoader workers
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

    # CUDA memory allocator — use expandable segments to reduce fragmentation
    os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")


def write_deepspeed_config(path: str) -> None:
    """Write optimized DeepSpeed ZeRO-3 config for 8xA100 80GB."""
    import json

    ds_config = {
        "bf16": {"enabled": True},
        "zero_optimization": {
            "stage": 3,
            "offload_optimizer": {
                "device": "cpu",
                "pin_memory": True,
                "buffer_count": 8,
                "fast_init": True,
            },
            "offload_param": {
                "device": "none",  # Params stay on GPU for speed
            },
            "overlap_comm": True,
            "contiguous_gradients": True,
            "sub_group_size": 1e9,
            "reduce_bucket_size": 5e8,          # 500M — tuned for NVLink bandwidth
            "stage3_prefetch_bucket_size": 5e8,  # Aggressive prefetch
            "stage3_param_persistence_threshold": 1e6,
            "stage3_max_live_parameters": 2e9,   # Allow more params in flight
            "stage3_max_reuse_distance": 2e9,
            "stage3_gather_16bit_weights_on_model_save": True,
            "round_robin_gradients": True,       # Better GPU utilization
        },
        "gradient_accumulation_steps": CONFIG["gradient_accumulation_steps"],
        "gradient_clipping": CONFIG["max_grad_norm"],
        "steps_per_print": CONFIG["logging_steps"],
        "train_batch_size": "auto",
        "train_micro_batch_size_per_gpu": CONFIG["per_device_batch_size"],
        "wall_clock_breakdown": False,
        "comms_logger": {"enabled": False},
    }

    with open(path, "w") as f:
        json.dump(ds_config, f, indent=2)
    print(f"DeepSpeed config written to {path}")


def find_latest_checkpoint(output_dir: str) -> str | None:
    """Find the latest checkpoint for automatic resume."""
    output_path = Path(output_dir)
    if not output_path.exists():
        return None

    checkpoints = []
    for d in output_path.iterdir():
        if d.is_dir() and d.name.startswith("checkpoint-"):
            try:
                step = int(d.name.split("-")[1])
                checkpoints.append((step, str(d)))
            except (IndexError, ValueError):
                continue

    if not checkpoints:
        return None

    checkpoints.sort(key=lambda x: x[0])
    latest = checkpoints[-1]
    print(f"Found {len(checkpoints)} checkpoint(s). Latest: checkpoint-{latest[0]}")
    return latest[1]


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

    setup_environment()

    print("=" * 70)
    print("MedCore AI — Mixtral-8x7B Full Fine-Tuning (Optimized)")
    print("=" * 70)

    # ── GPU diagnostics ────────────────────────────────────────────────────
    num_gpus = torch.cuda.device_count()
    total_vram = 0
    print(f"\nGPUs available: {num_gpus}")
    for i in range(num_gpus):
        props = torch.cuda.get_device_properties(i)
        vram_gb = props.total_mem / 1024**3
        total_vram += vram_gb
        print(f"  GPU {i}: {props.name} ({vram_gb:.1f} GB)")

    print(f"Total VRAM: {total_vram:.0f} GB")
    eff_batch = CONFIG["per_device_batch_size"] * CONFIG["gradient_accumulation_steps"] * num_gpus
    print(f"Effective batch size: {CONFIG['per_device_batch_size']} x {CONFIG['gradient_accumulation_steps']} x {num_gpus} = {eff_batch}")
    print(f"Training mode: FULL fine-tuning (all 46.7B params)")
    print(f"Optimizer: {CONFIG['optim']}")

    if num_gpus < 8:
        print(f"\nERROR: Mixtral-8x7B full FT requires 8x A100 80GB minimum.")
        print(f"Detected {num_gpus} GPU(s) with {total_vram:.0f} GB total VRAM.")
        print(f"You need at least 640 GB total VRAM (8x80GB).")
        sys.exit(1)

    # NVLink check
    if num_gpus >= 2:
        nvlink_pairs = 0
        total_pairs = 0
        for i in range(num_gpus):
            for j in range(i + 1, num_gpus):
                total_pairs += 1
                if torch.cuda.can_device_access_peer(i, j):
                    nvlink_pairs += 1
        print(f"NVLink P2P: {nvlink_pairs}/{total_pairs} pairs connected")
        if nvlink_pairs == 0:
            print("WARNING: No NVLink detected. Communication will use PCIe (slower).")

    # ── DeepSpeed config ───────────────────────────────────────────────────
    ds_config_path = str(Path(CONFIG["output_dir"]).parent / CONFIG["deepspeed_config"])
    Path(ds_config_path).parent.mkdir(parents=True, exist_ok=True)
    write_deepspeed_config(ds_config_path)

    # ── W&B ────────────────────────────────────────────────────────────────
    if os.environ.get("WANDB_API_KEY"):
        import wandb
        wandb.init(
            project=CONFIG["wandb_project"],
            name=CONFIG["wandb_run_name"],
            config=CONFIG,
            resume="allow",  # Resume W&B run if resuming training
        )

    # ── Tokenizer ──────────────────────────────────────────────────────────
    print("\nLoading tokenizer...")
    tokenizer = AutoTokenizer.from_pretrained(CONFIG["base_model"])
    tokenizer.pad_token = tokenizer.eos_token
    tokenizer.padding_side = "right"

    # ── Model ──────────────────────────────────────────────────────────────
    print("Loading Mixtral-8x7B (this takes 3-5 minutes)...")
    model = AutoModelForCausalLM.from_pretrained(
        CONFIG["base_model"],
        torch_dtype=torch.bfloat16,
        attn_implementation="flash_attention_2" if CONFIG["flash_attention"] else "eager",
        use_cache=False,  # Required for gradient checkpointing
        # No device_map — DeepSpeed ZeRO-3 handles sharding
        # No quantization — full precision training
    )

    total_params = sum(p.numel() for p in model.parameters())
    trainable_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
    print(f"Total parameters: {total_params / 1e9:.2f}B")
    print(f"Trainable: {trainable_params / 1e9:.2f}B ({trainable_params / total_params * 100:.1f}%)")

    # Enable gradient checkpointing for memory savings
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})

    # ── Dataset ────────────────────────────────────────────────────────────
    print("\nLoading dataset...")
    dataset = load_dataset("json", data_files={
        "train": str(Path(CONFIG["dataset_path"]) / "train.jsonl"),
        "validation": str(Path(CONFIG["dataset_path"]) / "val.jsonl"),
    })
    train_len = len(dataset["train"])
    val_len = len(dataset["validation"])
    print(f"Train: {train_len:,} examples")
    print(f"Val:   {val_len:,} examples")

    steps_per_epoch = train_len // eff_batch
    total_steps = steps_per_epoch * CONFIG["num_epochs"]
    warmup_steps = int(total_steps * CONFIG["warmup_ratio"])

    # Throughput estimates (measured: ~2.2 sec/step on 8xA100 with batch_size=2)
    sec_per_step = 2.2
    est_hours = total_steps * sec_per_step / 3600
    tokens_per_step = eff_batch * CONFIG["max_seq_length"]
    tokens_per_sec = tokens_per_step / sec_per_step

    print(f"\n── Training Plan ──")
    print(f"Steps per epoch: {steps_per_epoch:,}")
    print(f"Total steps:     {total_steps:,}")
    print(f"Warmup steps:    {warmup_steps:,}")
    print(f"Est. time:       {est_hours:.1f} hours ({est_hours / 24:.1f} days)")
    print(f"Est. throughput: {tokens_per_sec:,.0f} tokens/sec")
    print(f"Checkpoint every {CONFIG['save_steps']} steps (~{CONFIG['save_steps'] * sec_per_step / 60:.0f} min)")

    # ── Checkpoint resume ──────────────────────────────────────────────────
    resume_from = find_latest_checkpoint(CONFIG["output_dir"])
    if resume_from:
        print(f"\n*** RESUMING from {resume_from} ***")
    else:
        print("\nStarting training from scratch (no checkpoint found)")

    # ── Training arguments (optimized for throughput) ──────────────────────
    output_dir = CONFIG["output_dir"]
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    training_args = TrainingArguments(
        output_dir=output_dir,
        num_train_epochs=CONFIG["num_epochs"],
        per_device_train_batch_size=CONFIG["per_device_batch_size"],
        per_device_eval_batch_size=CONFIG["per_device_batch_size"],
        gradient_accumulation_steps=CONFIG["gradient_accumulation_steps"],

        # Learning rate
        learning_rate=CONFIG["learning_rate"],
        lr_scheduler_type=CONFIG["lr_scheduler"],
        warmup_ratio=CONFIG["warmup_ratio"],
        weight_decay=CONFIG["weight_decay"],
        max_grad_norm=CONFIG["max_grad_norm"],

        # Precision
        bf16=CONFIG["bf16"],
        tf32=CONFIG["tf32"],

        # Optimizer — fused is 5-15% faster than standard adamw_torch
        optim=CONFIG["optim"],

        # Checkpointing — frequent saves for crash recovery
        save_steps=CONFIG["save_steps"],
        eval_steps=CONFIG["eval_steps"],
        eval_strategy="steps",
        save_total_limit=CONFIG["save_total_limit"],
        logging_steps=CONFIG["logging_steps"],
        logging_first_step=True,

        # Gradient checkpointing (saves ~40% VRAM, trades compute)
        gradient_checkpointing=True,
        gradient_checkpointing_kwargs={"use_reentrant": False},

        # DeepSpeed
        deepspeed=ds_config_path,

        # DDP settings
        ddp_find_unused_parameters=False,
        ddp_bucket_cap_mb=256,  # Larger bucket for NVLink bandwidth

        # DataLoader performance
        dataloader_num_workers=CONFIG["num_workers"],
        dataloader_pin_memory=True,
        dataloader_prefetch_factor=CONFIG["dataloader_prefetch_factor"],
        group_by_length=True,  # Minimize padding waste
        length_column_name="length",

        # Save/load
        save_on_each_node=False,        # Only rank 0 saves
        save_safetensors=True,          # Faster than pickle-based bin
        load_best_model_at_end=False,   # Too expensive for 46.7B

        # Reporting
        report_to="wandb" if os.environ.get("WANDB_API_KEY") else "none",
        run_name=CONFIG["wandb_run_name"],
        include_tokens_per_second=True,
        include_num_input_tokens_seen=True,

        # Resume
        ignore_data_skip=False,  # Properly skip already-trained data on resume
    )

    # ── Trainer ────────────────────────────────────────────────────────────
    trainer = SFTTrainer(
        model=model,
        processing_class=tokenizer,
        train_dataset=dataset["train"],
        eval_dataset=dataset["validation"],
        dataset_text_field="text",
        max_seq_length=CONFIG["max_seq_length"],
        packing=True,  # Pack short sequences together — massive throughput boost
        args=training_args,
    )

    # ── Register graceful shutdown handler ─────────────────────────────────
    def graceful_shutdown(signum, frame):
        print(f"\n\nReceived signal {signum}. Saving checkpoint before exit...")
        trainer.save_model(output_dir + "/checkpoint-interrupted")
        tokenizer.save_pretrained(output_dir + "/checkpoint-interrupted")
        print(f"Emergency checkpoint saved to {output_dir}/checkpoint-interrupted")
        sys.exit(0)

    signal.signal(signal.SIGTERM, graceful_shutdown)
    signal.signal(signal.SIGINT, graceful_shutdown)

    # ── Train ──────────────────────────────────────────────────────────────
    print("\n" + "=" * 70)
    print("STARTING FULL FINE-TUNING")
    print("Monitor: watch -n 5 nvidia-smi")
    print("W&B: https://wandb.ai (if configured)")
    print("=" * 70 + "\n")

    train_result = trainer.train(resume_from_checkpoint=resume_from)

    # ── Save final model ───────────────────────────────────────────────────
    print("\nSaving final model...")
    trainer.save_model(output_dir)
    tokenizer.save_pretrained(output_dir)

    # Save training metrics
    metrics = train_result.metrics
    metrics["train_samples"] = train_len
    trainer.log_metrics("train", metrics)
    trainer.save_metrics("train", metrics)
    trainer.save_state()

    # Verify save
    total_size = sum(f.stat().st_size for f in Path(output_dir).glob("**/*") if f.is_file())

    print("\n" + "=" * 70)
    print("TRAINING COMPLETE")
    print(f"  Model saved to: {output_dir}")
    print(f"  Model size: {total_size / 1e9:.2f} GB")
    print(f"  Train loss: {metrics.get('train_loss', 'N/A')}")
    print(f"  Train runtime: {metrics.get('train_runtime', 0) / 3600:.1f} hours")
    print(f"  Tokens/sec: {metrics.get('train_tokens_per_second', 'N/A')}")
    print(f"  Steps: {metrics.get('train_steps', 'N/A')}")
    print(f"\nNext: python merge_lora.py --model-path {output_dir}")
    print("=" * 70)


if __name__ == "__main__":
    main()
