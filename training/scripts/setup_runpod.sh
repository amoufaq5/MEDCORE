#!/usr/bin/env bash
# MedCore AI - RunPod 8xA100 80GB Environment Setup
# For full fine-tuning of Mixtral-8x7B (46.7B params) with DeepSpeed ZeRO-3
# Usage: bash setup_runpod.sh [--repo-url <git_url>] [--branch <branch>] [--hf-token <token>]
set -euo pipefail

# ── Defaults ────────────────────────────────────────────────────────────────
REPO_URL="${REPO_URL:-https://github.com/your-org/MEDCORE.git}"
BRANCH="${BRANCH:-main}"
HF_TOKEN="${HF_TOKEN:-}"
MODEL_ID="mistralai/Mixtral-8x7B-v0.1"
PYTHON_VERSION="3.11"
WORKSPACE="/workspace"
MIN_GPUS=8
MIN_VRAM_GB=75  # A100 80GB, allow some margin

# ── Parse CLI args ──────────────────────────────────────────────────────────
while [[ $# -gt 0 ]]; do
    case "$1" in
        --repo-url) REPO_URL="$2"; shift 2 ;;
        --branch)   BRANCH="$2";   shift 2 ;;
        --hf-token) HF_TOKEN="$2"; shift 2 ;;
        *) echo "Unknown arg: $1"; exit 1 ;;
    esac
done

log() { echo -e "\n\033[1;36m>>> $1\033[0m"; }

# ── System dependencies ────────────────────────────────────────────────────
log "Installing system dependencies"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq \
    git git-lfs curl wget htop tmux nvtop \
    build-essential cmake ninja-build \
    libssl-dev libffi-dev zlib1g-dev libbz2-dev \
    libreadline-dev libsqlite3-dev liblzma-dev \
    software-properties-common > /dev/null 2>&1
git lfs install

# ── Python 3.11 (if not already present) ───────────────────────────────────
log "Ensuring Python ${PYTHON_VERSION}"
if ! command -v python${PYTHON_VERSION} &>/dev/null; then
    add-apt-repository -y ppa:deadsnakes/ppa
    apt-get update -qq
    apt-get install -y -qq \
        python${PYTHON_VERSION} python${PYTHON_VERSION}-venv python${PYTHON_VERSION}-dev
fi

# Create venv
VENV_DIR="${WORKSPACE}/medcore_venv"
log "Creating virtual environment at ${VENV_DIR}"
python${PYTHON_VERSION} -m venv "${VENV_DIR}"
source "${VENV_DIR}/bin/activate"

# ── Upgrade pip / install wheel ─────────────────────────────────────────────
log "Upgrading pip and installing build tools"
pip install --upgrade pip setuptools wheel --quiet

# ── CUDA verification ──────────────────────────────────────────────────────
log "Verifying CUDA and GPU configuration"
if ! command -v nvidia-smi &>/dev/null; then
    echo "ERROR: nvidia-smi not found. Is this a GPU instance?"
    exit 1
fi

nvidia-smi
echo ""

CUDA_VERSION=$(nvidia-smi | grep -oP 'CUDA Version: \K[0-9]+\.[0-9]+' || echo "unknown")
echo "Detected CUDA version: ${CUDA_VERSION}"

# ── Install PyTorch (CUDA 12.1) ────────────────────────────────────────────
log "Installing PyTorch with CUDA 12.1 support"
pip install torch torchvision torchaudio \
    --index-url https://download.pytorch.org/whl/cu121 --quiet

# Verify torch + CUDA + multi-GPU + NVLink
python -c "
import torch
print(f'PyTorch version : {torch.__version__}')
print(f'CUDA available  : {torch.cuda.is_available()}')
print(f'CUDA version    : {torch.version.cuda}')
print(f'GPU count       : {torch.cuda.device_count()}')

num_gpus = torch.cuda.device_count()
for i in range(num_gpus):
    props = torch.cuda.get_device_properties(i)
    vram = props.total_mem / 1024**3
    print(f'  GPU {i}: {props.name} ({vram:.1f} GB)')

assert torch.cuda.is_available(), 'CUDA not available!'

if num_gpus < ${MIN_GPUS}:
    print(f'\nWARNING: Detected {num_gpus} GPUs, but Mixtral-8x7B full FT requires ${MIN_GPUS}x A100 80GB.')
    print('Training may OOM or fail. Consider using a larger pod.')

# Check NVLink connectivity
if num_gpus >= 2:
    print(f'\nNVLink / P2P connectivity:')
    for i in range(num_gpus):
        for j in range(i + 1, min(num_gpus, i + 2)):
            can_p2p = torch.cuda.can_device_access_peer(i, j)
            print(f'  GPU {i} <-> GPU {j}: {\"NVLink\" if can_p2p else \"PCIe (slower)\"}')
print()
"

# ── Install flash-attn ────────────────────────────────────────────────────
log "Installing flash-attention"
pip install flash-attn --no-build-isolation --quiet 2>/dev/null || {
    echo "WARN: flash-attn wheel install failed, building from source..."
    MAX_JOBS=4 pip install flash-attn --no-build-isolation
}

# ── Install training requirements ──────────────────────────────────────────
log "Installing MedCore training dependencies"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REQUIREMENTS="${SCRIPT_DIR}/../requirements.txt"

if [[ -f "${REQUIREMENTS}" ]]; then
    pip install -r "${REQUIREMENTS}" --quiet
else
    echo "WARN: requirements.txt not found at ${REQUIREMENTS}, installing key deps directly"
    pip install transformers==4.40.0 accelerate==0.29.0 trl==0.8.6 \
        datasets==2.19.0 deepspeed==0.14.2 mpi4py \
        wandb evaluate scikit-learn sentencepiece protobuf \
        huggingface_hub aiohttp pandas tqdm datasketch --quiet
fi

# ── Verify DeepSpeed ──────────────────────────────────────────────────────
log "Verifying DeepSpeed installation"
ds_report

# ── Clone repository ───────────────────────────────────────────────────────
log "Cloning MedCore repository"
REPO_DIR="${WORKSPACE}/MEDCORE"
if [[ -d "${REPO_DIR}" ]]; then
    echo "Repository already exists at ${REPO_DIR}, pulling latest..."
    cd "${REPO_DIR}" && git fetch origin && git checkout "${BRANCH}" && git pull origin "${BRANCH}"
else
    git clone --branch "${BRANCH}" --depth 1 "${REPO_URL}" "${REPO_DIR}"
fi

# ── Download Mixtral-8x7B-v0.1 ────────────────────────────────────────────
log "Downloading ${MODEL_ID} (this will take 20-40 minutes on first run)"
MODEL_DIR="${WORKSPACE}/models/mixtral-8x7b-v0.1"
mkdir -p "${WORKSPACE}/models"

if [[ -n "${HF_TOKEN}" ]]; then
    echo "Using provided HF token for authentication."
    export HUGGING_FACE_HUB_TOKEN="${HF_TOKEN}"
fi

python -c "
from huggingface_hub import snapshot_download
import os

token = os.environ.get('HUGGING_FACE_HUB_TOKEN') or os.environ.get('HF_TOKEN') or None
print(f'Downloading ${MODEL_ID} to ${MODEL_DIR}...')
print('Mixtral-8x7B is ~93GB — this will take a while.')
snapshot_download(
    repo_id='${MODEL_ID}',
    local_dir='${MODEL_DIR}',
    token=token,
    ignore_patterns=['*.gguf', 'consolidated*'],
)
print('Download complete.')
"

# Verify model download
python -c "
from pathlib import Path
model_dir = Path('${MODEL_DIR}')
weight_files = list(model_dir.glob('*.safetensors')) or list(model_dir.glob('*.bin'))
total_size = sum(f.stat().st_size for f in model_dir.glob('**/*') if f.is_file())
print(f'Model files: {len(weight_files)} weight files')
print(f'Total size: {total_size / 1e9:.1f} GB')
assert total_size > 50e9, f'Model seems too small ({total_size / 1e9:.1f} GB). Expected ~93GB for Mixtral-8x7B.'
print('Model download verified.')
"

# ── Create workspace directories ──────────────────────────────────────────
log "Creating workspace directories"
mkdir -p "${WORKSPACE}/data/raw" \
         "${WORKSPACE}/data/processed" \
         "${WORKSPACE}/checkpoints/medcore-v2" \
         "${WORKSPACE}/outputs" \
         "${WORKSPACE}/logs"

# ── Summary ────────────────────────────────────────────────────────────────
log "Setup complete!"
cat <<EOF

╔════════════════════════════════════════════════════════════════════╗
║  MedCore AI - RunPod 8xA100 80GB Environment Ready               ║
╠════════════════════════════════════════════════════════════════════╣
║  Training mode : Full fine-tuning (ALL 46.7B params)              ║
║  Model         : Mixtral-8x7B-v0.1 (Sparse MoE)                  ║
║  DeepSpeed     : ZeRO Stage 3 + CPU optimizer offload             ║
║  Python venv   : ${VENV_DIR}                                      ║
║  Repository    : ${REPO_DIR}                                      ║
║  Model weights : ${MODEL_DIR}                                     ║
║  Data dir      : ${WORKSPACE}/data                                ║
║  Checkpoints   : ${WORKSPACE}/checkpoints/medcore-v2              ║
╚════════════════════════════════════════════════════════════════════╝

Activate the environment:
  source ${VENV_DIR}/bin/activate

Run full fine-tuning (8 GPUs with DeepSpeed):
  cd ${REPO_DIR}/training
  deepspeed --num_gpus=8 finetune.py

Monitor training:
  watch -n 5 nvidia-smi
  tail -f ${WORKSPACE}/logs/training.log

EOF
