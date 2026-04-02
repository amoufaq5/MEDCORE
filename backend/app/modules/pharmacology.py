"""Drug interaction engine."""

from typing import Any

import httpx
import structlog

from backend.app.config import get_settings

logger = structlog.get_logger(__name__)
settings = get_settings()

OPENFDA_BASE = "https://api.fda.gov/drug"


async def check_drug_interactions(drug_names: list[str]) -> list[dict[str, Any]]:
    """Check for interactions between a list of drugs using OpenFDA.

    Returns list of potential interaction warnings.
    """
    if len(drug_names) < 2:
        return []

    interactions = []
    async with httpx.AsyncClient(timeout=15.0) as client:
        for i, drug_a in enumerate(drug_names):
            for drug_b in drug_names[i + 1 :]:
                interaction = await _check_pair(client, drug_a, drug_b)
                if interaction:
                    interactions.append(interaction)

    return interactions


async def _check_pair(client: httpx.AsyncClient, drug_a: str, drug_b: str) -> dict[str, Any] | None:
    """Check interaction between two specific drugs via OpenFDA label search."""
    try:
        params = {
            "search": f'drug_interactions:"{drug_a}" AND openfda.generic_name:"{drug_b}"',
            "limit": 1,
        }
        if settings.FDA_API_KEY:
            params["api_key"] = settings.FDA_API_KEY

        response = await client.get(f"{OPENFDA_BASE}/label.json", params=params)
        if response.status_code == 200:
            data = response.json()
            results = data.get("results", [])
            if results:
                interactions_text = results[0].get("drug_interactions", [""])[0]
                if drug_b.lower() in interactions_text.lower():
                    return {
                        "drug_a": drug_a,
                        "drug_b": drug_b,
                        "description": interactions_text[:500],
                        "source": "OpenFDA Drug Labels",
                        "severity": "check_required",
                    }
    except Exception as e:
        logger.warning("drug_interaction_check_failed", drug_a=drug_a, drug_b=drug_b, error=str(e))

    return None


async def get_drug_info(drug_name: str) -> dict[str, Any] | None:
    """Fetch drug information from OpenFDA."""
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            params = {
                "search": f'openfda.generic_name:"{drug_name}" OR openfda.brand_name:"{drug_name}"',
                "limit": 1,
            }
            if settings.FDA_API_KEY:
                params["api_key"] = settings.FDA_API_KEY

            response = await client.get(f"{OPENFDA_BASE}/label.json", params=params)
            if response.status_code == 200:
                data = response.json()
                results = data.get("results", [])
                if results:
                    r = results[0]
                    openfda = r.get("openfda", {})
                    return {
                        "brand_name": openfda.get("brand_name", [None])[0],
                        "generic_name": openfda.get("generic_name", [None])[0],
                        "drug_class": openfda.get("pharm_class_epc", []),
                        "indications": r.get("indications_and_usage", [""])[0][:500],
                        "contraindications": r.get("contraindications", [""])[0][:500],
                        "warnings": r.get("warnings", [""])[0][:500],
                        "adverse_reactions": r.get("adverse_reactions", [""])[0][:500],
                        "dosage": r.get("dosage_and_administration", [""])[0][:500],
                    }
    except Exception as e:
        logger.warning("drug_info_fetch_failed", drug_name=drug_name, error=str(e))

    return None


def build_pharmacology_context(
    query_drug: str,
    current_medications: list[dict[str, Any]],
    allergies: list[dict[str, Any]],
) -> str:
    """Build pharmacology context for the inference prompt."""
    parts = ["Pharmacology Context:"]
    parts.append(f"Query drug: {query_drug}")

    if current_medications:
        med_list = ", ".join(m.get("name", "") for m in current_medications)
        parts.append(f"Current medications: {med_list}")

    if allergies:
        allergy_list = ", ".join(
            f"{a.get('allergen', '')} ({a.get('severity', 'unknown')})" for a in allergies
        )
        parts.append(f"Known allergies: {allergy_list}")

    return "\n".join(parts)
