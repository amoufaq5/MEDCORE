"""GMP compliance analysis engine."""

import json
import re
from pathlib import Path
from typing import Any

import structlog

logger = structlog.get_logger(__name__)

REGULATIONS_PATH = Path(__file__).resolve().parents[3] / "config" / "regulations_db.json"


def _load_regulations() -> dict[str, Any]:
    """Load GMP regulations database."""
    try:
        with open(REGULATIONS_PATH) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError) as e:
        logger.warning("regulations_db_load_failed", error=str(e))
        return {}


def analyze_gmp_document(text: str, document_type: str) -> dict[str, Any]:
    """Analyze a GMP document for compliance.

    Checks for required sections, regulation compliance, and common deficiencies.
    """
    regulations = _load_regulations()
    doc_reqs = regulations.get(document_type, {})

    if not doc_reqs:
        return {
            "compliance_score": None,
            "findings": [
                {
                    "title": "Unknown Document Type",
                    "severity": "info",
                    "description": f"Document type '{document_type}' not found in regulations database.",
                    "regulation": "N/A",
                    "corrective_action": "Verify the document type classification.",
                }
            ],
            "sections_found": [],
            "sections_missing": [],
        }

    findings: list[dict[str, Any]] = []
    sections_found: list[str] = []
    sections_missing: list[str] = []
    text_lower = text.lower()

    # Check required sections
    required_sections = doc_reqs.get("required_sections", [])
    for section in required_sections:
        section_name = section.get("name", "")
        # Simple keyword check — production system would use NLP
        keywords = section_name.lower().split()
        found = all(kw in text_lower for kw in keywords)

        if found:
            sections_found.append(section_name)
        else:
            sections_missing.append(section_name)
            findings.append({
                "title": f"Missing Section: {section_name}",
                "severity": "major",
                "description": section.get("description", f"Required section '{section_name}' not found in document."),
                "regulation": _get_regulation_ref(doc_reqs, section_name),
                "corrective_action": f"Add the '{section_name}' section with all required content.",
            })

    # Check for common deficiencies
    common_deficiencies = doc_reqs.get("common_deficiencies", [])
    for deficiency in common_deficiencies:
        pattern = deficiency.get("detection_pattern", "")
        if pattern:
            try:
                if re.search(pattern, text_lower):
                    findings.append({
                        "title": deficiency.get("title", "Deficiency Found"),
                        "severity": deficiency.get("severity", "minor"),
                        "description": deficiency.get("description", ""),
                        "regulation": deficiency.get("regulation", "N/A"),
                        "corrective_action": deficiency.get("corrective_action", "Review and correct."),
                    })
            except re.error:
                continue

    # Check for missing key terms that should appear
    applicable_regs = doc_reqs.get("applicable_regulations", [])
    for reg in applicable_regs:
        ref = reg.get("reference", "")
        key_terms = reg.get("key_terms", [])
        for term in key_terms:
            if term.lower() not in text_lower:
                findings.append({
                    "title": f"Missing Reference: {term}",
                    "severity": "minor",
                    "description": f"Expected term '{term}' from regulation {ref} not found.",
                    "regulation": ref,
                    "corrective_action": f"Ensure compliance with {ref} by addressing '{term}'.",
                })

    # Calculate compliance score
    total_checks = len(required_sections) + len(common_deficiencies)
    if total_checks > 0:
        critical_count = sum(1 for f in findings if f["severity"] == "critical")
        major_count = sum(1 for f in findings if f["severity"] == "major")
        minor_count = sum(1 for f in findings if f["severity"] == "minor")

        penalty = critical_count * 15 + major_count * 8 + minor_count * 3
        score = max(0, 100 - penalty)
    else:
        score = 50  # Unknown type, baseline score

    return {
        "compliance_score": score,
        "findings": findings,
        "sections_found": sections_found,
        "sections_missing": sections_missing,
        "document_type": document_type,
        "total_checks": total_checks,
    }


def _get_regulation_ref(doc_reqs: dict[str, Any], section_name: str) -> str:
    """Get the applicable regulation reference for a section."""
    for reg in doc_reqs.get("applicable_regulations", []):
        if section_name.lower() in reg.get("applies_to", "").lower():
            return reg.get("reference", "N/A")
    # Return first regulation as default
    regs = doc_reqs.get("applicable_regulations", [])
    return regs[0].get("reference", "N/A") if regs else "N/A"
