"""Schema validation for training examples."""

import argparse
import json
from pathlib import Path


REQUIRED_FIELDS = ["text"]
VALID_DOMAINS = {"clinical", "pharmacology", "radiology", "pharma_qa", "general"}


def validate_example(example: dict, line_num: int) -> list[str]:
    """Validate a single training example. Returns list of errors."""
    errors = []

    for field in REQUIRED_FIELDS:
        if field not in example:
            errors.append(f"Line {line_num}: Missing required field '{field}'")

    text = example.get("text", "")
    if not isinstance(text, str):
        errors.append(f"Line {line_num}: 'text' must be a string")
    elif len(text) < 50:
        errors.append(f"Line {line_num}: 'text' too short ({len(text)} chars)")

    # Check Mistral chat format
    if "<s>[INST]" not in text:
        errors.append(f"Line {line_num}: Missing [INST] tag")
    if "</s>" not in text:
        errors.append(f"Line {line_num}: Missing </s> tag")

    domain = example.get("domain", "")
    if domain and domain not in VALID_DOMAINS:
        errors.append(f"Line {line_num}: Invalid domain '{domain}'")

    return errors


def main():
    parser = argparse.ArgumentParser(description="Validate training dataset")
    parser.add_argument("--input", type=str, default="data/processed/train.jsonl")
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"File not found: {input_path}")
        return

    total = 0
    valid = 0
    all_errors: list[str] = []

    with open(input_path) as f:
        for i, line in enumerate(f, 1):
            total += 1
            try:
                example = json.loads(line)
                errors = validate_example(example, i)
                if errors:
                    all_errors.extend(errors)
                else:
                    valid += 1
            except json.JSONDecodeError:
                all_errors.append(f"Line {i}: Invalid JSON")

    print(f"Validated {total} examples: {valid} valid, {total - valid} invalid")

    if all_errors:
        print(f"\nFirst 20 errors:")
        for error in all_errors[:20]:
            print(f"  {error}")
        if len(all_errors) > 20:
            print(f"  ... and {len(all_errors) - 20} more")
    else:
        print("All examples passed validation!")


if __name__ == "__main__":
    main()
