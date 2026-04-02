#!/usr/bin/env bash
# MedCore AI - RunPod A100 Environment Setup
# Usage: bash setup_runpod.sh [--repo-url <git_url>] [--branch <branch>] [--hf-token <token>]
set -euo pipefail

# ── Defaults ────────────────────────────────────────────────────────────────
REPO_URL="${REPO_URL:-https://github.com/your-org/MEDCORE.git}"
BRANCH="${BRANCH:-main}"
HF_TOKEN="${HF_TOKEN:-}"
MODEL_ID="mistralai/Mistral-7B-v0.3"
PYTHON_VERSION="3.11"
WORKSPACE="/workspace"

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
log "Verifying CUDA"
if ! command -v nvidia-smi &>/dev/null; then
    echo "ERROR: nvidia-smi not found. Is this a GPU instance?"
    exit 1
fi

nvidia-smi
echo ""
echo "CUDA devices visible to PyTorch will be verified after torch install."

CUDA_VERSION=$(nvidia-smi | grep -oP 'CUDA Version: \K[0-9]+\.[0-9]+' || echo "unknown")
echo "Detected CUDA version: ${CUDA_VERSION}"

# ── Install PyTorch (CUDA 12.1) ────────────────────────────────────────────
log "Installing PyTorch with CUDA 12.1 support"
pip install torch torchvision torchaudio \
    --index-url https://download.pytorch.org/whl/cu121 --quiet

# Verify torch + CUDA
python -c "
import torch
print(f'PyTorch version : {torch.__version__}')
print(f'CUDA available  : {torch.cuda.is_available()}')
print(f'CUDA version    : {torch.version.cuda}')
print(f'GPU count       : {torch.cuda.device_count()}')
for i in range(torch.cuda.device_count()):
    props = torch.cuda.get_device_properties(i)
    vram = props.total_mem / 1024**3
    print(f'  GPU {i}: {props.name} ({vram:.1f} GB)')
assert torch.cuda.is_available(), 'CUDA not available!'
"

# ── Install flash-attn (must be built from source for some setups) ─────────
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
    pip install transformers==4.40.0 accelerate==0.29.0 peft==0.10.0 trl==0.8.6 \
        bitsandbytes==0.43.1 datasets==2.19.0 deepspeed==0.14.2 \
        wandb evaluate scikit-learn sentencepiece protobuf \
        huggingface_hub aiohttp pandas tqdm datasketch --quiet
fi

# ── Clone repository ───────────────────────────────────────────────────────
log "Cloning MedCore repository"
REPO_DIR="${WORKSPACE}/MEDCORE"
if [[ -d "${REPO_DIR}" ]]; then
    echo "Repository already exists at ${REPO_DIR}, pulling latest..."
    cd "${REPO_DIR}" && git fetch origin && git checkout "${BRANCH}" && git pull origin "${BRANCH}"
else
    git clone --branch "${BRANCH}" --depth 1 "${REPO_URL}" "${REPO_DIR}"
fi

# ── Download Mistral-7B-v0.3 ──────────────────────────────────────────────
log "Downloading ${MODEL_ID}"
MODEL_DIR="${WORKSPACE}/models/mistral-7b-v0.3"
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
snapshot_download(
    repo_id='${MODEL_ID}',
    local_dir='${MODEL_DIR}',
    token=token,
    ignore_patterns=['*.gguf', '*.bin', 'consolidated*'],
)
print('Download complete.')
"

# ── Create convenience directories ─────────────────────────────────────────
log "Creating workspace directories"
mkdir -p "${WORKSPACE}/data/raw" \
         "${WORKSPACE}/data/processed" \
         "${WORKSPACE}/checkpoints" \
         "${WORKSPACE}/outputs" \
         "${WORKSPACE}/logs"

# ── Summary ────────────────────────────────────────────────────────────────
log "Setup complete!"
cat <<EOF

╔════════════════════════════════════════════════════════════════╗
║  MedCore AI - RunPod Environment Ready                       ║
╠════════════════════════════════════════════════════════════════╣
║  Python venv   : ${VENV_DIR}                                 ║
║  Repository    : ${REPO_DIR}                                 ║
║  Model weights : ${MODEL_DIR}                                ║
║  Data dir      : ${WORKSPACE}/data                           ║
║  Checkpoints   : ${WORKSPACE}/checkpoints                    ║
╚════════════════════════════════════════════════════════════════╝

Activate the environment:
  source ${VENV_DIR}/bin/activate

Run fine-tuning:
  cd ${REPO_DIR}/training
  python finetune.py --base-model ${MODEL_DIR} --dataset ${WORKSPACE}/data/processed/train.jsonl

EOF
