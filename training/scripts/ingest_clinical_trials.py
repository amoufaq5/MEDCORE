"""ClinicalTrials.gov API v2 ingestion."""

import argparse
import json
import time
from pathlib import Path

import httpx
from tqdm import tqdm

CT_API = "https://clinicaltrials.gov/api/v2/studies"


def fetch_trials(max_records: int = 5000, output_dir: Path = Path("data/raw")) -> int:
    """Fetch completed interventional trials with results from ClinicalTrials.gov."""
    output_file = output_dir / "clinical_trials.jsonl"
    count = 0
    page_token = None

    params = {
        "format": "json",
        "pageSize": 100,
        "filter.overallStatus": "COMPLETED",
        "filter.phase": "PHASE2,PHASE3,PHASE4",
        "filter.studyType": "INTERVENTIONAL",
        "fields": "NCTId,BriefTitle,OfficialTitle,BriefSummary,Condition,InterventionName,InterventionType,PrimaryOutcomeMeasure,PrimaryOutcomeDescription,EligibilityCriteria,EnrollmentCount,Phase,StudyType",
    }

    with httpx.Client(timeout=30.0) as client, open(output_file, "w") as f:
        pbar = tqdm(total=max_records, desc="Clinical trials")
        while count < max_records:
            if page_token:
                params["pageToken"] = page_token

            try:
                resp = client.get(CT_API, params=params)
                resp.raise_for_status()
                data = resp.json()

                studies = data.get("studies", [])
                if not studies:
                    break

                for study in studies:
                    proto = study.get("protocolSection", {})
                    ident = proto.get("identificationModule", {})
                    desc = proto.get("descriptionModule", {})
                    conds = proto.get("conditionsModule", {})
                    interventions = proto.get("armsInterventionsModule", {})
                    outcomes = proto.get("outcomesModule", {})
                    eligibility = proto.get("eligibilityModule", {})
                    design = proto.get("designModule", {})

                    record = {
                        "nct_id": ident.get("nctId", ""),
                        "title": ident.get("briefTitle", ""),
                        "official_title": ident.get("officialTitle", ""),
                        "summary": desc.get("briefSummary", ""),
                        "conditions": conds.get("conditions", []),
                        "interventions": [
                            {"name": i.get("name", ""), "type": i.get("type", "")}
                            for i in interventions.get("interventions", [])
                        ],
                        "primary_outcomes": [
                            {"measure": o.get("measure", ""), "description": o.get("description", "")}
                            for o in outcomes.get("primaryOutcomes", [])
                        ],
                        "eligibility": eligibility.get("eligibilityCriteria", ""),
                        "phases": design.get("phases", []),
                        "enrollment": design.get("enrollmentInfo", {}).get("count"),
                        "source": "clinicaltrials_gov",
                    }
                    f.write(json.dumps(record) + "\n")
                    count += 1
                    pbar.update(1)

                    if count >= max_records:
                        break

                page_token = data.get("nextPageToken")
                if not page_token:
                    break

                time.sleep(0.3)
            except Exception as e:
                print(f"Error: {e}")
                time.sleep(2)
                continue

        pbar.close()

    print(f"Saved {count} clinical trials to {output_file}")
    return count


def main():
    parser = argparse.ArgumentParser(description="Ingest ClinicalTrials.gov data")
    parser.add_argument("--max-records", type=int, default=100000)
    parser.add_argument("--output-dir", type=str, default="data/raw")
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    fetch_trials(args.max_records, output_dir)


if __name__ == "__main__":
    main()
