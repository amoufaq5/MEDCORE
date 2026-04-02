"""QLoRA fine-tuning script for Mistral-7B on medical data.

Run on RunPod A100 80GB. Not for local Mac execution.
"""

import os
from pathlib import Path

# Configuration — modify directly rather than argparse for ease of use
CONFIG = {
    "base_model": "/workspace/models/mistral-7b-v0.3",
    "dataset_path": "/workspace/data/processed",
    "output_dir": "/workspace/checkpoints/medcore-v1",
    # QLoRA
    "lora_r": 64,
    "lora_alpha": 128,
    "lora_dropout": 0.05,
    "target_modules": ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
    # Training
    "num_epochs": 3,
    "batch_size": 4,
    "gradient_accumulation_steps": 8,
    "learning_rate": 2e-4,
    "lr_scheduler": "cosine",
    "warmup_ratio": 0.03,
    "max_seq_length": 4096,
    # Precision
    "bf16": True,
    "tf32": True,
    "flash_attention": True,
    # Checkpointing
    "save_steps": 500,
    "eval_steps": 500,
    "save_total_limit": 3,
    # W&B
    "wandb_project": "medcore-ai",
    "wandb_run_name": "mistral7b-medical-v1",
}


def main():
    # These imports are GPU-only — will fail on Mac (intentional)
    import torch
    from datasets import load_dataset
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    from transformers import (
        AutoModelForCausalLM,
        AutoTokenizer,
        BitsAndBytesConfig,
        TrainingArguments,
    )
    from trl import SFTTrainer

    print("=" * 60)
    print("MedCore AI — QLoRA Fine-Tuning")
    print("=" * 60)
    print(f"GPU: {torch.cuda.get_device_name(0)}")
    print(f"VRAM: {torch.cuda.get_device_properties(0).total_mem / 1e9:.1f} GB")
    print(f"Base model: {CONFIG['base_model']}")
    print(f"Dataset: {CONFIG['dataset_path']}")

    # W&B setup
    if os.environ.get("WANDB_API_KEY"):
        import wandb
        wandb.init(project=CONFIG["wandb_project"], name=CONFIG["wandb_run_name"], config=CONFIG)

    # Load tokenizer
    tokenizer = AutoTokenizer.from_pretrained(CONFIG["base_model"])
    tokenizer.pad_token = tokenizer.eos_token
    tokenizer.padding_side = "right"

    # Quantization config
    bnb_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.bfloat16,
        bnb_4bit_use_double_quant=True,
    )

    # Load model
    model = AutoModelForCausalLM.from_pretrained(
        CONFIG["base_model"],
        quantization_config=bnb_config,
        device_map="auto",
        torch_dtype=torch.bfloat16,
        attn_implementation="flash_attention_2" if CONFIG["flash_attention"] else "eager",
    )
    model.config.use_cache = False
    model = prepare_model_for_kbit_training(model)

    # LoRA config
    lora_config = LoraConfig(
        r=CONFIG["lora_r"],
        lora_alpha=CONFIG["lora_alpha"],
        lora_dropout=CONFIG["lora_dropout"],
        target_modules=CONFIG["target_modules"],
        bias="none",
        task_type="CAUSAL_LM",
    )
    model = get_peft_model(model, lora_config)
    model.print_trainable_parameters()

    # Load dataset
    dataset = load_dataset("json", data_files={
        "train": str(Path(CONFIG["dataset_path"]) / "train.jsonl"),
        "validation": str(Path(CONFIG["dataset_path"]) / "val.jsonl"),
    })
    print(f"Train: {len(dataset['train'])}, Val: {len(dataset['validation'])}")

    # Training arguments
    output_dir = CONFIG["output_dir"]
    training_args = TrainingArguments(
        output_dir=output_dir,
        num_train_epochs=CONFIG["num_epochs"],
        per_device_train_batch_size=CONFIG["batch_size"],
        gradient_accumulation_steps=CONFIG["gradient_accumulation_steps"],
        learning_rate=CONFIG["learning_rate"],
        lr_scheduler_type=CONFIG["lr_scheduler"],
        warmup_ratio=CONFIG["warmup_ratio"],
        bf16=CONFIG["bf16"],
        tf32=CONFIG["tf32"],
        save_steps=CONFIG["save_steps"],
        eval_steps=CONFIG["eval_steps"],
        eval_strategy="steps",
        save_total_limit=CONFIG["save_total_limit"],
        logging_steps=10,
        report_to="wandb" if os.environ.get("WANDB_API_KEY") else "none",
        run_name=CONFIG["wandb_run_name"],
        gradient_checkpointing=True,
        optim="paged_adamw_8bit",
        max_grad_norm=0.3,
        group_by_length=True,
        dataloader_num_workers=4,
    )

    # Check for checkpoint resumption
    resume_from = None
    checkpoints = sorted(Path(output_dir).glob("checkpoint-*")) if Path(output_dir).exists() else []
    if checkpoints:
        resume_from = str(checkpoints[-1])
        print(f"Resuming from checkpoint: {resume_from}")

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
    print("\nStarting training...")
    trainer.train(resume_from_checkpoint=resume_from)

    # Save final adapter
    trainer.save_model(output_dir)
    tokenizer.save_pretrained(output_dir)
    print(f"\nAdapter saved to {output_dir}")

    # Auto-merge
    print("\nMerging LoRA weights...")
    from training.merge_lora import merge_lora
    merge_lora(CONFIG["base_model"], output_dir, f"{output_dir}/merged_model")

    print("\n" + "=" * 60)
    print("Training complete!")
    print("=" * 60)


if __name__ == "__main__":
    main()
