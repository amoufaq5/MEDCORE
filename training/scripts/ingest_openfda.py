"""OpenFDA drug labels and adverse events ingestion."""

import argparse
import json
import os
import time
from pathlib import Path

import httpx
from tqdm import tqdm

FDA_BASE = "https://api.fda.gov/drug"


def fetch_drug_labels(api_key: str, max_records: int = 10000, output_dir: Path = Path("data/raw")) -> int:
    """Fetch drug labels from OpenFDA."""
    output_file = output_dir / "openfda_labels.jsonl"
    count = 0
    skip = 0
    batch_size = 100

    with httpx.Client(timeout=30.0) as client, open(output_file, "w") as f:
        pbar = tqdm(total=max_records, desc="Drug labels")
        while count < max_records:
            params = {"limit": batch_size, "skip": skip}
            if api_key:
                params["api_key"] = api_key

            try:
                resp = client.get(f"{FDA_BASE}/label.json", params=params)
                if resp.status_code == 404:
                    break
                resp.raise_for_status()
                data = resp.json()
                results = data.get("results", [])
                if not results:
                    break

                for r in results:
                    openfda = r.get("openfda", {})
                    record = {
                        "brand_name": openfda.get("brand_name", [None])[0] if openfda.get("brand_name") else None,
                        "generic_name": openfda.get("generic_name", [None])[0] if openfda.get("generic_name") else None,
                        "drug_class": openfda.get("pharm_class_epc", []),
                        "indications": (r.get("indications_and_usage") or [""])[0][:2000],
                        "contraindications": (r.get("contraindications") or [""])[0][:2000],
                        "warnings": (r.get("warnings") or [""])[0][:2000],
                        "drug_interactions": (r.get("drug_interactions") or [""])[0][:2000],
                        "dosage": (r.get("dosage_and_administration") or [""])[0][:2000],
                        "adverse_reactions": (r.get("adverse_reactions") or [""])[0][:2000],
                        "mechanism_of_action": (r.get("mechanism_of_action") or [""])[0][:2000],
                        "source": "openfda",
                    }
                    f.write(json.dumps(record) + "\n")
                    count += 1
                    pbar.update(1)

                skip += batch_size
                time.sleep(0.2)
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 429:
                    time.sleep(5)
                    continue
                break
            except Exception as e:
                print(f"Error: {e}")
                break

        pbar.close()

    print(f"Saved {count} drug labels to {output_file}")
    return count


def fetch_adverse_events(api_key: str, max_records: int = 5000, output_dir: Path = Path("data/raw")) -> int:
    """Fetch adverse event reports from OpenFDA."""
    output_file = output_dir / "openfda_events.jsonl"
    count = 0
    skip = 0
    batch_size = 100

    with httpx.Client(timeout=30.0) as client, open(output_file, "w") as f:
        pbar = tqdm(total=max_records, desc="Adverse events")
        while count < max_records:
            params = {"limit": batch_size, "skip": skip, "search": "serious:1"}
            if api_key:
                params["api_key"] = api_key

            try:
                resp = client.get(f"{FDA_BASE}/event.json", params=params)
                if resp.status_code == 404:
                    break
                resp.raise_for_status()
                data = resp.json()
                results = data.get("results", [])
                if not results:
                    break

                for r in results:
                    drugs = []
                    for drug in r.get("patient", {}).get("drug", []):
                        drugs.append({
                            "name": drug.get("medicinalproduct", ""),
                            "indication": drug.get("drugindication", ""),
                            "characterization": drug.get("drugcharacterization", ""),
                        })

                    reactions = [rx.get("reactionmeddrapt", "") for rx in r.get("patient", {}).get("reaction", [])]

                    record = {
                        "drugs": drugs,
                        "reactions": reactions,
                        "serious": r.get("serious", ""),
                        "seriousness_death": r.get("seriousnessother", ""),
                        "patient_sex": r.get("patient", {}).get("patientsex", ""),
                        "patient_age": r.get("patient", {}).get("patientonsetage", ""),
                        "source": "openfda_events",
                    }
                    f.write(json.dumps(record) + "\n")
                    count += 1
                    pbar.update(1)

                skip += batch_size
                time.sleep(0.2)
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 429:
                    time.sleep(5)
                    continue
                break
            except Exception:
                break

        pbar.close()

    print(f"Saved {count} adverse events to {output_file}")
    return count


def main():
    parser = argparse.ArgumentParser(description="Ingest OpenFDA drug data")
    parser.add_argument("--max-labels", type=int, default=150000)
    parser.add_argument("--max-events", type=int, default=200000)
    parser.add_argument("--output-dir", type=str, default="data/raw")
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    api_key = os.environ.get("FDA_API_KEY", "")

    fetch_drug_labels(api_key, args.max_labels, output_dir)
    fetch_adverse_events(api_key, args.max_events, output_dir)


if __name__ == "__main__":
    main()
