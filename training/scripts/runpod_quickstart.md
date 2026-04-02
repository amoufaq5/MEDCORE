# MedCore AI - RunPod Deployment Guide

## Prerequisites

- RunPod account with billing configured
- Hugging Face account with access to `mistralai/Mistral-7B-v0.3`
- (Optional) Weights & Biases account for experiment tracking

## Step 1: Create a RunPod Instance

1. Go to [runpod.io](https://runpod.io) and navigate to **GPU Cloud > Deploy**.
2. Select a template:
   - **Image**: `runpod/pytorch:2.2.0-py3.11-cuda12.1.0-devel-ubuntu22.04`
   - **GPU**: 1x A100 80GB (recommended) or 1x A100 40GB (minimum)
   - **Volume**: 100 GB persistent volume mounted at `/workspace`
3. Set environment variables before launch:
   - `HF_TOKEN` = your Hugging Face access token
   - `WANDB_API_KEY` = your W&B API key (optional)
4. Click **Deploy**.

## Step 2: Connect to the Instance

Option A - Web terminal: Click **Connect** in the RunPod dashboard.

Option B - SSH:
```bash
ssh root@<pod-ip> -p <port> -i ~/.ssh/your_key
```

## Step 3: Run the Setup Script

```bash
# If the repo is not yet on the machine:
cd /workspace
git clone https://github.com/your-org/MEDCORE.git
cd MEDCORE/training/scripts

# Run setup (downloads model, installs deps)
bash setup_runpod.sh --hf-token "$HF_TOKEN"
```

This will:
- Install system dependencies
- Create a Python 3.11 virtual environment at `/workspace/medcore_venv`
- Install all training dependencies from `requirements.txt`
- Verify CUDA and GPU availability
- Download `Mistral-7B-v0.3` to `/workspace/models/mistral-7b-v0.3`
- Create workspace directories for data, checkpoints, and logs

Setup takes approximately 15-25 minutes depending on network speed.

## Step 4: Ingest Training Data

Activate the environment, then run the ingestion scripts:

```bash
source /workspace/medcore_venv/bin/activate
cd /workspace/MEDCORE/training

# PubMed abstracts (main source)
python scripts/ingest_pubmed.py \
    --max-per-query 5000 \
    --output-dir /workspace/data/raw/pubmed

# OpenFDA drug labels
python scripts/ingest_openfda.py \
    --max-records 10000 \
    --output-dir /workspace/data/raw/openfda

# ClinicalTrials.gov
python scripts/ingest_clinical_trials.py \
    --max-records 5000 \
    --output-dir /workspace/data/raw/clinical_trials
```

## Step 5: Format and Clean the Dataset

```bash
# Convert raw data to QA pairs in Mistral chat format
python scripts/format_dataset.py \
    --input-dir /workspace/data/raw \
    --output-dir /workspace/data/processed

# Deduplicate, filter, and clean
python scripts/clean_dataset.py \
    --input /workspace/data/processed/train.jsonl \
    --output /workspace/data/processed/train_clean.jsonl

python scripts/clean_dataset.py \
    --input /workspace/data/processed/val.jsonl \
    --output /workspace/data/processed/val_clean.jsonl

# Validate schema
python scripts/validate_dataset.py \
    --input /workspace/data/processed/train_clean.jsonl
```

## Step 6: Fine-tune the Model (QLoRA)

```bash
# Set W&B project (optional)
export WANDB_PROJECT="medcore-finetune"

python finetune.py \
    --base-model /workspace/models/mistral-7b-v0.3 \
    --dataset /workspace/data/processed/train_clean.jsonl \
    --val-dataset /workspace/data/processed/val_clean.jsonl \
    --output-dir /workspace/checkpoints/medcore-qlora \
    --epochs 3 \
    --batch-size 4 \
    --learning-rate 2e-4
```

Training on 50k examples takes approximately 6-8 hours on a single A100 80GB.

To resume from a checkpoint:
```bash
python finetune.py \
    --base-model /workspace/models/mistral-7b-v0.3 \
    --dataset /workspace/data/processed/train_clean.jsonl \
    --output-dir /workspace/checkpoints/medcore-qlora \
    --resume
```

## Step 7: Merge LoRA Adapters

```bash
python merge_lora.py \
    --base-model /workspace/models/mistral-7b-v0.3 \
    --adapter-path /workspace/checkpoints/medcore-qlora/final \
    --output-dir /workspace/outputs/medcore-merged
```

## Step 8: Train the Router Model

```bash
python train_router.py \
    --dataset /workspace/data/processed/train_clean.jsonl \
    --output-dir /workspace/checkpoints/medcore-router \
    --epochs 5
```

## Step 9: Run Evaluations

```bash
python evaluation/run_benchmarks.py \
    --model-path /workspace/outputs/medcore-merged \
    --output-dir /workspace/outputs/eval_results

python evaluation/test_emergency.py \
    --model-path /workspace/outputs/medcore-merged
```

## Troubleshooting

### Out of memory during training
- Reduce `--batch-size` to 2 or 1
- Reduce `--max-seq-length` (default 2048)
- Ensure gradient checkpointing is enabled (it is by default)

### flash-attn installation fails
```bash
MAX_JOBS=4 pip install flash-attn --no-build-isolation
```

### Hugging Face gated model access denied
- Accept the model license at https://huggingface.co/mistralai/Mistral-7B-v0.3
- Ensure your HF_TOKEN has read access

### Checkpoint files not found on resume
- Check that `--output-dir` matches the previous run
- Look for `checkpoint-*` directories inside the output dir

## Cost Estimate

| Resource | Approx. Cost |
|----------|-------------|
| A100 80GB (Community Cloud) | ~$1.50/hr |
| Full pipeline (ingest + train + eval) | ~$15-20 |
| Volume storage (100GB) | ~$0.10/hr |
