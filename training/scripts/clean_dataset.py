"""Dataset cleaning: dedup, PII scrub, quality filter, domain balance."""

import argparse
import json
import re
from pathlib import Path

from tqdm import tqdm

try:
    from datasketch import MinHash, MinHashLSH
    HAS_DATASKETCH = True
except ImportError:
    HAS_DATASKETCH = False
    print("Warning: datasketch not installed. Dedup will use exact matching only.")

# PII patterns
PII_PATTERNS = [
    (r"\b\d{3}-\d{2}-\d{4}\b", "[SSN_REDACTED]"),  # SSN
    (r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b", "[PHONE_REDACTED]"),  # Phone
    (r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", "[EMAIL_REDACTED]"),  # Email
    (r"\b\d{1,5}\s+\w+\s+(Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Drive|Dr|Lane|Ln)\b", "[ADDRESS_REDACTED]"),  # Address
]

MIN_TOKENS = 100
MAX_TOKENS = 3800


def estimate_tokens(text: str) -> int:
    """Rough token count estimate (words * 1.3)."""
    return int(len(text.split()) * 1.3)


def scrub_pii(text: str) -> str:
    """Remove PII patterns from text."""
    for pattern, replacement in PII_PATTERNS:
        text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
    return text


def is_quality(text: str) -> bool:
    """Check if text meets quality criteria."""
    if not text or len(text.strip()) < 50:
        return False
    # Check for garbled text (high ratio of non-alpha chars)
    alpha_ratio = sum(c.isalpha() or c.isspace() for c in text) / max(len(text), 1)
    if alpha_ratio < 0.5:
        return False
    return True


def build_minhash(text: str, num_perm: int = 128) -> "MinHash":
    """Build MinHash for a text string."""
    m = MinHash(num_perm=num_perm)
    for word in text.lower().split():
        m.update(word.encode("utf-8"))
    return m


def main():
    parser = argparse.ArgumentParser(description="Clean training dataset")
    parser.add_argument("--input", type=str, default="data/processed/train.jsonl")
    parser.add_argument("--output", type=str, default="data/processed/train_clean.jsonl")
    parser.add_argument("--similarity-threshold", type=float, default=0.8)
    args = parser.parse_args()

    input_path = Path(args.input)
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Load all examples
    examples = []
    with open(input_path) as f:
        for line in f:
            try:
                examples.append(json.loads(line))
            except json.JSONDecodeError:
                continue

    print(f"Loaded {len(examples)} examples")
    stats = {"original": len(examples), "deduped": 0, "length_filtered": 0, "pii_scrubbed": 0, "quality_filtered": 0}

    # Step 1: Deduplication
    if HAS_DATASKETCH:
        lsh = MinHashLSH(threshold=args.similarity_threshold, num_perm=128)
        unique_examples = []
        for i, ex in enumerate(tqdm(examples, desc="Dedup")):
            text = ex.get("text", "")
            mh = build_minhash(text)
            result = lsh.query(mh)
            if not result:
                lsh.insert(f"doc_{i}", mh)
                unique_examples.append(ex)
        stats["deduped"] = len(examples) - len(unique_examples)
        examples = unique_examples
    else:
        seen_hashes = set()
        unique_examples = []
        for ex in examples:
            text_hash = hash(ex.get("text", "")[:500])
            if text_hash not in seen_hashes:
                seen_hashes.add(text_hash)
                unique_examples.append(ex)
        stats["deduped"] = len(examples) - len(unique_examples)
        examples = unique_examples

    print(f"After dedup: {len(examples)} (removed {stats['deduped']})")

    # Step 2: Length filter
    filtered = []
    for ex in examples:
        text = ex.get("text", "")
        tokens = estimate_tokens(text)
        if MIN_TOKENS <= tokens <= MAX_TOKENS:
            filtered.append(ex)
    stats["length_filtered"] = len(examples) - len(filtered)
    examples = filtered
    print(f"After length filter: {len(examples)} (removed {stats['length_filtered']})")

    # Step 3: PII scrub
    for ex in tqdm(examples, desc="PII scrub"):
        original = ex.get("text", "")
        scrubbed = scrub_pii(original)
        if scrubbed != original:
            ex["text"] = scrubbed
            stats["pii_scrubbed"] += 1

    print(f"PII scrubbed in {stats['pii_scrubbed']} examples")

    # Step 4: Quality filter
    quality = []
    for ex in examples:
        if is_quality(ex.get("text", "")):
            quality.append(ex)
    stats["quality_filtered"] = len(examples) - len(quality)
    examples = quality
    print(f"After quality filter: {len(examples)} (removed {stats['quality_filtered']})")

    # Step 5: Domain balance check
    domain_counts: dict[str, int] = {}
    for ex in examples:
        domain = ex.get("domain", "general")
        domain_counts[domain] = domain_counts.get(domain, 0) + 1

    print("\nDomain distribution:")
    for domain, count in sorted(domain_counts.items()):
        pct = count / len(examples) * 100 if examples else 0
        warning = " *** WARNING: UNDERREPRESENTED ***" if pct < 10 else ""
        print(f"  {domain}: {count} ({pct:.1f}%){warning}")

    # Write output
    with open(output_path, "w") as f:
        for ex in examples:
            f.write(json.dumps(ex) + "\n")

    print(f"\nFinal dataset: {len(examples)} examples")
    print(f"Saved to: {output_path}")


if __name__ == "__main__":
    main()
