"""Merge LoRA adapter weights into base model."""

import argparse
import sys
from pathlib import Path


def merge_lora(base_model_path: str, adapter_path: str, output_path: str) -> None:
    """Merge LoRA adapter into base model and save."""
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    print(f"Loading base model from {base_model_path}...")
    model = AutoModelForCausalLM.from_pretrained(
        base_model_path,
        torch_dtype=torch.bfloat16,
        device_map="cpu",
    )
    tokenizer = AutoTokenizer.from_pretrained(base_model_path)

    print(f"Loading LoRA adapter from {adapter_path}...")
    model = PeftModel.from_pretrained(model, adapter_path)

    print("Merging weights...")
    model = model.merge_and_unload()

    output = Path(output_path)
    output.mkdir(parents=True, exist_ok=True)

    print(f"Saving merged model to {output_path}...")
    model.save_pretrained(output_path)
    tokenizer.save_pretrained(output_path)

    # Print model size
    total_size = sum(f.stat().st_size for f in output.glob("**/*") if f.is_file())
    print(f"Model size: {total_size / 1e9:.2f} GB")

    # Quick inference test
    print("\nRunning quick inference test...")
    tokenizer = AutoTokenizer.from_pretrained(output_path)
    model = AutoModelForCausalLM.from_pretrained(output_path, torch_dtype=torch.bfloat16, device_map="auto")

    test_prompt = "<s>[INST] What are the common symptoms of Type 2 Diabetes? [/INST]"
    inputs = tokenizer(test_prompt, return_tensors="pt").to(model.device)
    with torch.no_grad():
        outputs = model.generate(**inputs, max_new_tokens=100, temperature=0.3, do_sample=True)
    response = tokenizer.decode(outputs[0], skip_special_tokens=True)
    print(f"Test response: {response[:200]}...")
    print("\nMerge complete!")


def main():
    parser = argparse.ArgumentParser(description="Merge LoRA adapter into base model")
    parser.add_argument("--base-model", type=str, default="/workspace/models/mistral-7b-v0.3")
    parser.add_argument("--adapter", type=str, default="/workspace/checkpoints/medcore-v1")
    parser.add_argument("--output", type=str, default="/workspace/checkpoints/medcore-v1/merged_model")
    args = parser.parse_args()

    merge_lora(args.base_model, args.adapter, args.output)


if __name__ == "__main__":
    main()
