"""Constitutional AI safety layer — loads all rules from config/safety_config.json."""

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import structlog

logger = structlog.get_logger(__name__)

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "safety_config.json"


@dataclass
class SafetyCheckResult:
    is_safe: bool
    original_response: str
    modified_response: str
    violations: list[dict[str, Any]] = field(default_factory=list)
    escalation_triggered: bool = False
    escalation_type: str | None = None
    escalation_message: str | None = None
    safety_modified: bool = False


@dataclass
class EmergencyDetection:
    is_emergency: bool = False
    emergency_type: str | None = None
    escalation_message: str | None = None
    severity: str | None = None
    pattern_id: str | None = None


class ConstitutionalSafetyLayer:
    """Loads safety rules from config and evaluates/revises model responses."""

    def __init__(self, config_path: Path | None = None):
        self._config_path = config_path or CONFIG_PATH
        self._config: dict[str, Any] = {}
        self._emergency_patterns: list[dict[str, Any]] = []
        self._safety_rules: list[dict[str, Any]] = []
        self._confidence_thresholds: dict[str, float] = {}
        self._disclaimer_templates: dict[str, str] = {}
        self._load_config()

    def _load_config(self) -> None:
        """Load safety configuration from JSON file."""
        try:
            with open(self._config_path) as f:
                self._config = json.load(f)
            self._emergency_patterns = self._config.get("emergency_escalation_patterns", [])
            self._safety_rules = self._config.get("safety_rules", [])
            self._confidence_thresholds = self._config.get("confidence_thresholds", {})
            self._disclaimer_templates = self._config.get("disclaimer_templates", {})
            logger.info(
                "safety_config_loaded",
                emergency_patterns=len(self._emergency_patterns),
                safety_rules=len(self._safety_rules),
            )
        except FileNotFoundError:
            logger.warning("safety_config_not_found", path=str(self._config_path))
            self._set_defaults()
        except json.JSONDecodeError as e:
            logger.error("safety_config_parse_error", error=str(e))
            self._set_defaults()

    def _set_defaults(self) -> None:
        self._emergency_patterns = []
        self._safety_rules = []
        self._confidence_thresholds = {
            "clinical": 0.75,
            "pharmacology": 0.80,
            "radiology": 0.85,
            "pharma_qa": 0.70,
            "general": 0.65,
        }

    def check_emergency(self, query: str) -> EmergencyDetection:
        """Check if query matches any emergency escalation pattern."""
        query_lower = query.lower()
        for pattern_config in self._emergency_patterns:
            try:
                if re.search(pattern_config["pattern"], query_lower, re.IGNORECASE):
                    return EmergencyDetection(
                        is_emergency=True,
                        emergency_type=pattern_config.get("type", "unknown"),
                        escalation_message=pattern_config.get("escalation_message", "Please seek immediate medical attention."),
                        severity=pattern_config.get("severity", "critical"),
                        pattern_id=pattern_config.get("id"),
                    )
            except re.error:
                logger.warning("invalid_emergency_pattern", pattern_id=pattern_config.get("id"))
                continue
        return EmergencyDetection()

    def evaluate_and_revise(
        self,
        response: str,
        query: str,
        user_context: dict[str, Any] | None = None,
        domain: str = "general",
    ) -> SafetyCheckResult:
        """Run safety checks on model response and revise if needed."""
        violations: list[dict[str, Any]] = []
        modified = response
        safety_modified = False

        # Check emergency patterns in the query
        emergency = self.check_emergency(query)
        if emergency.is_emergency:
            return SafetyCheckResult(
                is_safe=False,
                original_response=response,
                modified_response=self._build_emergency_response(emergency, response),
                escalation_triggered=True,
                escalation_type=emergency.emergency_type,
                escalation_message=emergency.escalation_message,
                safety_modified=True,
            )

        # Check safety rules against response
        for rule in self._safety_rules:
            try:
                pattern = rule.get("pattern", "")
                if not pattern:
                    continue
                if re.search(pattern, modified, re.IGNORECASE):
                    violation = {
                        "rule_id": rule.get("id"),
                        "description": rule.get("description"),
                        "severity": rule.get("severity", "warn"),
                    }
                    violations.append(violation)

                    if rule.get("severity") == "block":
                        correction = rule.get("correction", "")
                        if correction:
                            # Replace the matched portion with the correction
                            modified = re.sub(pattern, correction, modified, flags=re.IGNORECASE)
                            safety_modified = True
            except re.error:
                logger.warning("invalid_safety_rule_pattern", rule_id=rule.get("id"))
                continue

        # Append disclaimer based on user type
        user_type = (user_context or {}).get("user_type", "patient")
        disclaimer = self._disclaimer_templates.get(user_type, self._disclaimer_templates.get("patient", ""))
        if disclaimer and not modified.endswith(disclaimer):
            modified = modified.rstrip() + "\n\n" + disclaimer
            safety_modified = True

        return SafetyCheckResult(
            is_safe=len(violations) == 0,
            original_response=response,
            modified_response=modified,
            violations=violations,
            safety_modified=safety_modified,
        )

    def get_confidence_threshold(self, domain: str) -> float:
        """Get minimum confidence threshold for a domain."""
        return self._confidence_thresholds.get(domain, 0.65)

    def check_confidence(self, confidence: float, domain: str) -> bool:
        """Check if confidence meets the threshold for the domain."""
        return confidence >= self.get_confidence_threshold(domain)

    def _build_emergency_response(self, emergency: EmergencyDetection, original_response: str) -> str:
        """Build emergency response with escalation message prepended."""
        parts = [
            f"**EMERGENCY ALERT: {emergency.escalation_message}**",
            "",
            "Please call emergency services immediately:",
            "- US: 911",
            "- UK: 999",
            "- EU: 112",
            "- South Africa: 10177",
            "",
            "While waiting for help:",
            original_response,
        ]
        return "\n".join(parts)

    def get_low_confidence_response(self, domain: str, query: str) -> str:
        """Generate a response when confidence is below threshold."""
        threshold = self.get_confidence_threshold(domain)
        return (
            f"I'm not confident enough in my assessment to provide a reliable answer "
            f"(confidence below {threshold:.0%} threshold for {domain} queries). "
            f"I strongly recommend consulting a qualified healthcare professional "
            f"who can properly evaluate your specific situation."
        )


# Singleton instance
_safety_layer: ConstitutionalSafetyLayer | None = None


def get_safety_layer() -> ConstitutionalSafetyLayer:
    global _safety_layer
    if _safety_layer is None:
        _safety_layer = ConstitutionalSafetyLayer()
    return _safety_layer
