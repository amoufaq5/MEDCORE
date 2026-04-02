"""DeBERTa-v3-base router training for medical domain classification."""

import argparse
import json
from pathlib import Path

CONFIG = {
    "base_model": "microsoft/deberta-v3-base",
    "output_dir": "/workspace/checkpoints/router/deberta-medical",
    "num_labels": 5,
    "label_map": {"clinical": 0, "pharmacology": 1, "radiology": 2, "pharma_qa": 3, "general": 4},
    "max_length": 256,
    "batch_size": 32,
    "learning_rate": 2e-5,
    "num_epochs": 5,
    "warmup_ratio": 0.1,
}


def main():
    import torch
    from datasets import Dataset
    from sklearn.metrics import accuracy_score, classification_report
    from transformers import (
        AutoModelForSequenceClassification,
        AutoTokenizer,
        Trainer,
        TrainingArguments,
    )

    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=str, default="/workspace/data/processed/train.jsonl")
    parser.add_argument("--output", type=str, default=CONFIG["output_dir"])
    args = parser.parse_args()

    label_map = CONFIG["label_map"]
    reverse_map = {v: k for k, v in label_map.items()}

    # Build router dataset from training data
    examples = []
    with open(args.dataset) as f:
        for line in f:
            try:
                record = json.loads(line)
                text = record.get("text", "")
                domain = record.get("domain", "general")
                # Extract the user query from the training format
                if "[/INST]" in text:
                    query = text.split("[/INST]")[0].split("[/CONTEXT]")[-1].strip()
                else:
                    query = text[:256]
                if domain in label_map:
                    examples.append({"text": query, "label": label_map[domain]})
            except json.JSONDecodeError:
                continue

    print(f"Router dataset: {len(examples)} examples")

    dataset = Dataset.from_list(examples)
    split = dataset.train_test_split(test_size=0.1, seed=42)

    tokenizer = AutoTokenizer.from_pretrained(CONFIG["base_model"])
    model = AutoModelForSequenceClassification.from_pretrained(
        CONFIG["base_model"],
        num_labels=CONFIG["num_labels"],
        id2label=reverse_map,
        label2id=label_map,
    )

    def tokenize(batch):
        return tokenizer(batch["text"], padding="max_length", truncation=True, max_length=CONFIG["max_length"])

    tokenized = split.map(tokenize, batched=True)

    def compute_metrics(eval_pred):
        preds = eval_pred.predictions.argmax(-1)
        acc = accuracy_score(eval_pred.label_ids, preds)
        return {"accuracy": acc}

    training_args = TrainingArguments(
        output_dir=args.output,
        num_train_epochs=CONFIG["num_epochs"],
        per_device_train_batch_size=CONFIG["batch_size"],
        per_device_eval_batch_size=CONFIG["batch_size"],
        learning_rate=CONFIG["learning_rate"],
        warmup_ratio=CONFIG["warmup_ratio"],
        eval_strategy="epoch",
        save_strategy="epoch",
        load_best_model_at_end=True,
        metric_for_best_model="accuracy",
        report_to="wandb" if Path("/workspace").exists() else "none",
        bf16=torch.cuda.is_available(),
    )

    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=tokenized["train"],
        eval_dataset=tokenized["test"],
        compute_metrics=compute_metrics,
    )

    trainer.train()
    trainer.save_model(args.output)
    tokenizer.save_pretrained(args.output)

    # Final evaluation
    preds = trainer.predict(tokenized["test"])
    pred_labels = preds.predictions.argmax(-1)
    true_labels = preds.label_ids
    print("\nClassification Report:")
    print(classification_report(true_labels, pred_labels, target_names=list(label_map.keys())))


if __name__ == "__main__":
    main()
