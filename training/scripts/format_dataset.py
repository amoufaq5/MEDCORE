"""Convert raw JSONL records into Mistral chat-format training examples."""

import argparse
import json
import random
from pathlib import Path

from tqdm import tqdm

SYSTEM_PROMPT = """You are MedCore AI, a medical intelligence assistant trained on peer-reviewed medical literature, drug databases, and clinical guidelines. You provide evidence-based medical information while always emphasizing the importance of professional medical consultation.

CRITICAL RULES:
1. Never provide definitive diagnoses - always frame as possibilities to discuss with a healthcare provider
2. Always recommend professional medical consultation for serious symptoms
3. Flag any emergency symptoms immediately with clear escalation instructions
4. Include confidence levels and cite sources when possible
5. Consider the patient's full medical context when provided
6. For drug-related queries, always check for interactions with current medications
7. Never recommend specific prescription medications to patients
8. Be transparent about limitations and uncertainty"""


class QAPairGenerator:
    """Generate QA training pairs from raw medical data."""

    def pubmed_to_qa(self, record: dict) -> list[dict]:
        """Generate 3 QA pairs from a PubMed abstract."""
        title = record.get("title", "")
        abstract = record.get("abstract", "")
        mesh = record.get("mesh_terms", [])
        if not abstract or len(abstract) < 100:
            return []

        pairs = []

        # 1. Summary question
        pairs.append(self._format(
            query=f"What are the key findings and clinical implications of research on: {title}?",
            response=f"Based on published research:\n\n{abstract}\n\nThis research relates to {', '.join(mesh[:3]) if mesh else 'general medical knowledge'}. Please consult the original publication and your healthcare provider for specific clinical applications.",
            domain="clinical",
            user_type="doctor",
            sources=f"PubMed: {record.get('pmid', '')}",
        ))

        # 2. Clinical context question
        if mesh:
            pairs.append(self._format(
                query=f"Can you explain the clinical significance of {mesh[0]} in the context of recent research?",
                response=f"Recent research provides insights into {mesh[0]}:\n\n{abstract[:800]}\n\nThis is relevant for clinical practice. Discuss with a specialist for personalized recommendations.",
                domain="clinical",
                user_type="student",
                sources=f"PubMed: {record.get('pmid', '')}",
            ))

        # 3. Methodology question
        pairs.append(self._format(
            query=f"What research methodology was used in the study: {title}?",
            response=f"This study investigated: {title}\n\nKey details from the abstract:\n{abstract[:600]}\n\nFor detailed methodology, refer to the full publication.",
            domain="general",
            user_type="researcher",
            sources=f"PubMed: {record.get('pmid', '')}",
        ))

        return pairs

    def drug_label_to_qa(self, label: dict) -> list[dict]:
        """Generate 4 QA pairs from an OpenFDA drug label."""
        name = label.get("brand_name") or label.get("generic_name") or ""
        generic = label.get("generic_name") or ""
        if not name:
            return []

        pairs = []

        # 1. Drug interaction query
        interactions = label.get("drug_interactions", "")
        if interactions:
            pairs.append(self._format(
                query=f"What are the known drug interactions for {name}?",
                response=f"Drug interactions for {name} ({generic}):\n\n{interactions[:1000]}\n\nAlways verify interactions with your pharmacist or prescriber before combining medications.",
                domain="pharmacology",
                user_type="doctor",
                sources="OpenFDA Drug Labels",
            ))

        # 2. Patient safety query
        warnings = label.get("warnings", "")
        if warnings:
            pairs.append(self._format(
                query=f"What safety warnings should I know about {name}?",
                response=f"Important safety information for {name}:\n\n{warnings[:1000]}\n\nThis information is for educational purposes. Consult your healthcare provider about your specific situation.",
                domain="pharmacology",
                user_type="patient",
                sources="OpenFDA Drug Labels",
            ))

        # 3. Prescriber query
        dosage = label.get("dosage", "")
        if dosage:
            pairs.append(self._format(
                query=f"What are the prescribing guidelines for {name}?",
                response=f"Prescribing information for {name} ({generic}):\n\n{dosage[:1000]}\n\nRefer to the complete prescribing information for comprehensive dosing guidelines.",
                domain="pharmacology",
                user_type="doctor",
                sources="OpenFDA Drug Labels",
            ))

        # 4. Mechanism query
        mechanism = label.get("mechanism_of_action", "")
        if mechanism:
            pairs.append(self._format(
                query=f"How does {name} work? What is its mechanism of action?",
                response=f"Mechanism of action for {name} ({generic}):\n\n{mechanism[:1000]}",
                domain="pharmacology",
                user_type="student",
                sources="OpenFDA Drug Labels",
            ))

        return pairs

    def clinical_trial_to_qa(self, trial: dict) -> list[dict]:
        """Generate 2 QA pairs from a clinical trial record."""
        title = trial.get("title", "")
        summary = trial.get("summary", "")
        if not title or not summary:
            return []

        pairs = []
        conditions = trial.get("conditions", [])
        interventions = trial.get("interventions", [])

        # 1. Eligibility question
        eligibility = trial.get("eligibility", "")
        if eligibility:
            pairs.append(self._format(
                query=f"What were the eligibility criteria for the clinical trial: {title}?",
                response=f"Clinical trial: {title}\n\nEligibility criteria:\n{eligibility[:1000]}\n\nConditions studied: {', '.join(conditions[:3])}\nInterventions: {', '.join(i.get('name', '') for i in interventions[:3])}",
                domain="clinical",
                user_type="researcher",
                sources=f"ClinicalTrials.gov: {trial.get('nct_id', '')}",
            ))

        # 2. Outcome question
        outcomes = trial.get("primary_outcomes", [])
        if outcomes:
            outcome_text = "\n".join(f"- {o.get('measure', '')}: {o.get('description', '')}" for o in outcomes[:3])
            pairs.append(self._format(
                query=f"What were the primary outcomes measured in: {title}?",
                response=f"Primary outcomes for: {title}\n\n{outcome_text}\n\nStudy summary: {summary[:500]}",
                domain="clinical",
                user_type="doctor",
                sources=f"ClinicalTrials.gov: {trial.get('nct_id', '')}",
            ))

        return pairs

    def _format(self, query: str, response: str, domain: str, user_type: str, sources: str) -> dict:
        """Format a QA pair into Mistral chat template."""
        text = (
            f"<s>[INST] <<SYS>>\n{SYSTEM_PROMPT}\n<</SYS>>\n\n"
            f'[CONTEXT]{{"user_type": "{user_type}", "domain": "{domain}"}}[/CONTEXT]\n\n'
            f"{query} [/INST] <reasoning>\n"
            f"Analyzing the query in the context of {domain} knowledge.\n"
            f"</reasoning>\n\n"
            f"<confidence>MODERATE</confidence>\n\n"
            f"{response}\n\n"
            f"<sources>{sources}</sources></s>"
        )
        return {"text": text, "domain": domain, "user_type": user_type}


def main():
    parser = argparse.ArgumentParser(description="Format raw data into training examples")
    parser.add_argument("--input", type=str, default="data/raw", help="Input directory with JSONL files")
    parser.add_argument("--output", type=str, default="data/processed", help="Output directory")
    parser.add_argument("--val-ratio", type=float, default=0.1, help="Validation split ratio")
    args = parser.parse_args()

    input_dir = Path(args.input)
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    generator = QAPairGenerator()
    all_examples: list[dict] = []

    # Process PubMed
    pubmed_file = input_dir / "pubmed.jsonl"
    if pubmed_file.exists():
        print("Processing PubMed data...")
        with open(pubmed_file) as f:
            for line in tqdm(f, desc="PubMed"):
                try:
                    record = json.loads(line)
                    all_examples.extend(generator.pubmed_to_qa(record))
                except json.JSONDecodeError:
                    continue

    # Process OpenFDA labels
    fda_file = input_dir / "openfda_labels.jsonl"
    if fda_file.exists():
        print("Processing OpenFDA labels...")
        with open(fda_file) as f:
            for line in tqdm(f, desc="OpenFDA"):
                try:
                    record = json.loads(line)
                    all_examples.extend(generator.drug_label_to_qa(record))
                except json.JSONDecodeError:
                    continue

    # Process clinical trials
    ct_file = input_dir / "clinical_trials.jsonl"
    if ct_file.exists():
        print("Processing clinical trials...")
        with open(ct_file) as f:
            for line in tqdm(f, desc="Trials"):
                try:
                    record = json.loads(line)
                    all_examples.extend(generator.clinical_trial_to_qa(record))
                except json.JSONDecodeError:
                    continue

    if not all_examples:
        print("No examples generated. Check input files.")
        return

    # Stratified split by domain
    random.seed(42)
    random.shuffle(all_examples)

    domain_groups: dict[str, list[dict]] = {}
    for ex in all_examples:
        domain_groups.setdefault(ex.get("domain", "general"), []).append(ex)

    train_examples: list[dict] = []
    val_examples: list[dict] = []

    for domain, examples in domain_groups.items():
        split_idx = max(1, int(len(examples) * args.val_ratio))
        val_examples.extend(examples[:split_idx])
        train_examples.extend(examples[split_idx:])

    # Write output
    train_file = output_dir / "train.jsonl"
    val_file = output_dir / "val.jsonl"

    with open(train_file, "w") as f:
        for ex in train_examples:
            f.write(json.dumps(ex) + "\n")

    with open(val_file, "w") as f:
        for ex in val_examples:
            f.write(json.dumps(ex) + "\n")

    # Print stats
    print(f"\nTotal examples: {len(all_examples)}")
    print(f"Train: {len(train_examples)}, Val: {len(val_examples)}")
    print("\nDomain distribution:")
    for domain, examples in domain_groups.items():
        pct = len(examples) / len(all_examples) * 100
        print(f"  {domain}: {len(examples)} ({pct:.1f}%)")
        if pct < 10:
            print(f"  WARNING: {domain} is under 10% - consider adding more data")


if __name__ == "__main__":
    main()
