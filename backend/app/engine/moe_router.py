"""MoE query classifier + expert routing. Rule-based MVP, drop-in replaceable by neural DeBERTa router."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import structlog

from backend.app.safety.constitutional_ai import get_safety_layer

logger = structlog.get_logger(__name__)

ROUTER_CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "router_labels.json"


@dataclass
class RouterDecision:
    """Router output — identical interface for rule-based and neural router."""

    primary_expert: str  # clinical, pharmacology, radiology, pharma_qa, general
    confidence: float  # 0.0 - 1.0
    is_emergency: bool
    emergency_type: str | None = None
    escalation_message: str | None = None
    reasoning: str = ""
    secondary_expert: str | None = None


class MedCoreRouter:
    """Rule-based router that classifies queries into medical domains.

    Designed to be replaced by a fine-tuned DeBERTa model.
    The interface (route method signature and RouterDecision return type) must remain identical.
    """

    def __init__(self, config_path: Path | None = None):
        self._config_path = config_path or ROUTER_CONFIG_PATH
        self._domains: dict[str, Any] = {}
        self._load_config()

    def _load_config(self) -> None:
        try:
            with open(self._config_path) as f:
                self._domains = json.load(f)
            logger.info("router_config_loaded", domains=list(self._domains.keys()))
        except (FileNotFoundError, json.JSONDecodeError) as e:
            logger.warning("router_config_load_failed", error=str(e))
            self._domains = self._default_domains()

    def _default_domains(self) -> dict[str, Any]:
        return {
            "clinical": {"keywords": ["symptom", "diagnosis", "disease", "pain", "fever", "cough", "treatment"]},
            "pharmacology": {"keywords": ["drug", "medication", "dose", "interaction", "side effect", "prescription"]},
            "radiology": {"keywords": ["xray", "x-ray", "ct scan", "mri", "image", "scan"], "triggers_on_image": True},
            "pharma_qa": {"keywords": ["gmp", "validation", "batch record", "hvac", "cleaning validation"]},
            "general": {"keywords": ["health", "wellness", "diet", "exercise", "sleep"]},
        }

    def route(
        self,
        query: str,
        user_type: str = "patient",
        has_image: bool = False,
        patient_context: dict[str, Any] | None = None,
    ) -> RouterDecision:
        """Classify a query into a medical domain and check for emergencies.

        Args:
            query: The user's query text
            user_type: The type of user making the query
            has_image: Whether the query includes an image attachment
            patient_context: Optional patient profile context

        Returns:
            RouterDecision with domain classification and emergency status
        """
        # Emergency check first
        safety = get_safety_layer()
        emergency = safety.check_emergency(query)
        if emergency.is_emergency:
            return RouterDecision(
                primary_expert="clinical",
                confidence=1.0,
                is_emergency=True,
                emergency_type=emergency.emergency_type,
                escalation_message=emergency.escalation_message,
                reasoning=f"Emergency pattern matched: {emergency.pattern_id}",
            )

        # Image triggers radiology
        if has_image:
            radiology_config = self._domains.get("radiology", {})
            if radiology_config.get("triggers_on_image", False):
                return RouterDecision(
                    primary_expert="radiology",
                    confidence=0.9,
                    is_emergency=False,
                    reasoning="Image attachment triggers radiology routing",
                    secondary_expert=self._get_secondary_domain(query, "radiology", user_type),
                )

        # Score each domain
        scores: dict[str, float] = {}
        query_lower = query.lower()

        for domain, config in self._domains.items():
            keywords = config.get("keywords", [])
            user_weights = config.get("user_type_weights", {})

            # Count keyword matches
            match_count = sum(1 for kw in keywords if kw.lower() in query_lower)
            if not keywords:
                continue

            score = match_count / len(keywords)

            # Apply user type weight
            weight = user_weights.get(user_type, 1.0)
            score *= weight

            scores[domain] = score

        if not scores or max(scores.values()) == 0:
            return RouterDecision(
                primary_expert="general",
                confidence=0.5,
                is_emergency=False,
                reasoning="No domain keywords matched; defaulting to general",
            )

        # Sort by score
        sorted_domains = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        primary = sorted_domains[0]
        secondary = sorted_domains[1] if len(sorted_domains) > 1 and sorted_domains[1][1] > 0 else None

        # Normalize confidence to 0.5-0.95 range for rule-based
        confidence = min(0.95, 0.5 + primary[1] * 2)

        return RouterDecision(
            primary_expert=primary[0],
            confidence=confidence,
            is_emergency=False,
            reasoning=f"Keyword match: {primary[0]}={primary[1]:.2f}" + (f", secondary {secondary[0]}={secondary[1]:.2f}" if secondary else ""),
            secondary_expert=secondary[0] if secondary else None,
        )

    def _get_secondary_domain(self, query: str, exclude: str, user_type: str) -> str | None:
        """Get second-best domain match."""
        query_lower = query.lower()
        best_domain = None
        best_score = 0.0

        for domain, config in self._domains.items():
            if domain == exclude:
                continue
            keywords = config.get("keywords", [])
            match_count = sum(1 for kw in keywords if kw.lower() in query_lower)
            if keywords and match_count > 0:
                score = match_count / len(keywords)
                weight = config.get("user_type_weights", {}).get(user_type, 1.0)
                score *= weight
                if score > best_score:
                    best_score = score
                    best_domain = domain

        return best_domain


# Singleton
_router: MedCoreRouter | None = None


def get_router() -> MedCoreRouter:
    global _router
    if _router is None:
        _router = MedCoreRouter()
    return _router
