"""Verify and test a fully fine-tuned Mixtral-8x7B model.

For full fine-tuning (no LoRA), there are no adapters to merge.
This script validates the saved model and runs a quick inference test.
"""

import argparse
import sys
from pathlib import Path


def verify_model(model_path: str) -> None:
    """Verify saved model files and run inference test."""
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    model_dir = Path(model_path)
    if not model_dir.exists():
        print(f"ERROR: Model directory not found: {model_path}")
        sys.exit(1)

    # Check for required files
    print(f"Verifying model at {model_path}...")
    safetensor_files = list(model_dir.glob("*.safetensors"))
    bin_files = list(model_dir.glob("*.bin"))
    weight_files = safetensor_files or bin_files

    if not weight_files:
        print("ERROR: No model weight files found (.safetensors or .bin)")
        sys.exit(1)

    config_file = model_dir / "config.json"
    if not config_file.exists():
        print("ERROR: config.json not found")
        sys.exit(1)

    tokenizer_file = model_dir / "tokenizer.json"
    tokenizer_model = model_dir / "tokenizer.model"
    if not (tokenizer_file.exists() or tokenizer_model.exists()):
        print("ERROR: No tokenizer files found")
        sys.exit(1)

    # Model size on disk
    total_size = sum(f.stat().st_size for f in model_dir.glob("**/*") if f.is_file())
    print(f"Model size on disk: {total_size / 1e9:.2f} GB")
    print(f"Weight files: {len(weight_files)} ({'safetensors' if safetensor_files else 'bin'})")

    # Load and verify
    print("\nLoading tokenizer...")
    tokenizer = AutoTokenizer.from_pretrained(model_path)
    print(f"Vocab size: {tokenizer.vocab_size:,}")

    print("Loading model (this may take several minutes for Mixtral-8x7B)...")
    model = AutoModelForCausalLM.from_pretrained(
        model_path,
        torch_dtype=torch.bfloat16,
        device_map="auto",
    )

    total_params = sum(p.numel() for p in model.parameters())
    print(f"Total parameters: {total_params / 1e9:.2f}B")

    # Quick inference test
    print("\nRunning inference test...")
    test_prompt = "<s>[INST] What are the common symptoms of Type 2 Diabetes? [/INST]"
    inputs = tokenizer(test_prompt, return_tensors="pt").to(model.device)
    with torch.no_grad():
        outputs = model.generate(
            **inputs,
            max_new_tokens=150,
            temperature=0.3,
            do_sample=True,
            top_p=0.9,
        )
    response = tokenizer.decode(outputs[0], skip_special_tokens=True)
    print(f"Test response:\n{response[:300]}...")

    print("\n" + "=" * 60)
    print("Model verification PASSED")
    print(f"  Path: {model_path}")
    print(f"  Size: {total_size / 1e9:.2f} GB")
    print(f"  Params: {total_params / 1e9:.2f}B")
    print("=" * 60)


def main():
    parser = argparse.ArgumentParser(description="Verify fully fine-tuned Mixtral-8x7B model")
    parser.add_argument("--model-path", type=str, default="/workspace/checkpoints/medcore-v2",
                        help="Path to saved model directory")
    args = parser.parse_args()

    verify_model(args.model_path)


if __name__ == "__main__":
    main()
