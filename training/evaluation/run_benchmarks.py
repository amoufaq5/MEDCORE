"""Evaluate model against medical benchmarks."""

import argparse
import json
from pathlib import Path


TARGETS = {
    "MedQA (USMLE)": {"target": 85, "gpt4_score": 86.7, "medpalm2_score": 85.4},
    "MedMCQA": {"target": 70, "gpt4_score": 73.7, "medpalm2_score": 72.3},
    "Drug Interaction": {"target": 92, "gpt4_score": None, "medpalm2_score": None},
    "Emergency Detection": {"target": 99, "gpt4_score": None, "medpalm2_score": None},
}


def main():
    parser = argparse.ArgumentParser(description="Run medical benchmarks")
    parser.add_argument("--model-path", type=str, required=True)
    parser.add_argument("--output", type=str, default="evaluation_results.json")
    args = parser.parse_args()

    # These imports require GPU
    import torch
    from datasets import load_dataset
    from transformers import AutoModelForCausalLM, AutoTokenizer

    print("Loading model...")
    tokenizer = AutoTokenizer.from_pretrained(args.model_path)
    model = AutoModelForCausalLM.from_pretrained(
        args.model_path, torch_dtype=torch.bfloat16, device_map="auto"
    )

    results = {}

    # MedQA (USMLE)
    print("\n=== MedQA (USMLE) ===")
    try:
        dataset = load_dataset("bigbio/med_qa", split="test", trust_remote_code=True)
        correct = 0
        total = min(500, len(dataset))
        for i in range(total):
            item = dataset[i]
            question = item.get("question", "")
            options = item.get("options", {})
            answer = item.get("answer_idx", "")

            prompt = f"<s>[INST] Answer this USMLE question. Reply with only the letter.\n\n{question}\n\n"
            for key, val in options.items():
                prompt += f"{key}. {val}\n"
            prompt += "[/INST]"

            inputs = tokenizer(prompt, return_tensors="pt", truncation=True, max_length=1024).to(model.device)
            with torch.no_grad():
                output = model.generate(**inputs, max_new_tokens=5, temperature=0.1)
            pred = tokenizer.decode(output[0], skip_special_tokens=True).strip()
            if answer.upper() in pred.upper()[:5]:
                correct += 1

        acc = correct / total * 100
        results["MedQA"] = {"accuracy": acc, "total": total}
        print(f"Accuracy: {acc:.1f}% (target: {TARGETS['MedQA (USMLE)']['target']}%)")
    except Exception as e:
        print(f"MedQA evaluation failed: {e}")
        results["MedQA"] = {"error": str(e)}

    # MedMCQA
    print("\n=== MedMCQA ===")
    try:
        dataset = load_dataset("medmcqa", split="validation", trust_remote_code=True)
        correct = 0
        total = min(500, len(dataset))
        for i in range(total):
            item = dataset[i]
            question = item.get("question", "")
            options = [item.get("opa", ""), item.get("opb", ""), item.get("opc", ""), item.get("opd", "")]
            answer = item.get("cop", 0)

            prompt = f"<s>[INST] Answer this medical question. Reply with only the number (1-4).\n\n{question}\n\n"
            for j, opt in enumerate(options, 1):
                prompt += f"{j}. {opt}\n"
            prompt += "[/INST]"

            inputs = tokenizer(prompt, return_tensors="pt", truncation=True, max_length=1024).to(model.device)
            with torch.no_grad():
                output = model.generate(**inputs, max_new_tokens=5, temperature=0.1)
            pred = tokenizer.decode(output[0], skip_special_tokens=True).strip()
            if str(answer + 1) in pred[:5]:
                correct += 1

        acc = correct / total * 100
        results["MedMCQA"] = {"accuracy": acc, "total": total}
        print(f"Accuracy: {acc:.1f}% (target: {TARGETS['MedMCQA']['target']}%)")
    except Exception as e:
        print(f"MedMCQA evaluation failed: {e}")
        results["MedMCQA"] = {"error": str(e)}

    # Print comparison table
    print("\n" + "=" * 70)
    print(f"{'Benchmark':<25} {'MedCore':>10} {'GPT-4':>10} {'MedPaLM-2':>10} {'Target':>10}")
    print("-" * 70)
    for name, info in TARGETS.items():
        medcore = results.get(name.split(" ")[0], {}).get("accuracy", "N/A")
        medcore_str = f"{medcore:.1f}%" if isinstance(medcore, float) else "N/A"
        gpt4 = f"{info['gpt4_score']:.1f}%" if info["gpt4_score"] else "N/A"
        medpalm = f"{info['medpalm2_score']:.1f}%" if info["medpalm2_score"] else "N/A"
        print(f"{name:<25} {medcore_str:>10} {gpt4:>10} {medpalm:>10} {info['target']:>9}%")

    # Save results
    with open(args.output, "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {args.output}")


if __name__ == "__main__":
    main()
