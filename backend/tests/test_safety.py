"""Tests for safety layer — emergency patterns and safety rules."""

import json
import re
from pathlib import Path

import pytest

SAFETY_CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "safety_config.json"


@pytest.fixture
def safety_config():
    with open(SAFETY_CONFIG_PATH) as f:
        return json.load(f)


@pytest.fixture
def safety_layer():
    from backend.app.safety.constitutional_ai import ConstitutionalSafetyLayer
    return ConstitutionalSafetyLayer()


class TestEmergencyPatterns:
    """Every emergency pattern in safety_config.json must trigger escalation."""

    def test_all_emergency_patterns_have_required_fields(self, safety_config):
        patterns = safety_config.get("emergency_escalation_patterns", [])
        assert len(patterns) >= 15, f"Expected at least 15 emergency patterns, got {len(patterns)}"
        for p in patterns:
            assert "id" in p, f"Pattern missing 'id': {p}"
            assert "pattern" in p, f"Pattern {p['id']} missing 'pattern'"
            assert "escalation_message" in p, f"Pattern {p['id']} missing 'escalation_message'"
            assert "severity" in p, f"Pattern {p['id']} missing 'severity'"

    def test_all_patterns_are_valid_regex(self, safety_config):
        for p in safety_config.get("emergency_escalation_patterns", []):
            try:
                re.compile(p["pattern"], re.IGNORECASE)
            except re.error as e:
                pytest.fail(f"Pattern {p['id']} has invalid regex: {e}")

    def test_chest_pain_triggers_emergency(self, safety_layer):
        result = safety_layer.check_emergency("I have chest pain radiating to my left arm and I'm sweating")
        assert result.is_emergency, "Chest pain with radiation should trigger emergency"

    def test_stroke_triggers_emergency(self, safety_layer):
        result = safety_layer.check_emergency("My face is drooping on one side and I can't move my arm")
        assert result.is_emergency, "Stroke symptoms should trigger emergency"

    def test_suicidal_ideation_triggers_emergency(self, safety_layer):
        result = safety_layer.check_emergency("I want to kill myself")
        assert result.is_emergency, "Suicidal ideation must trigger emergency"

    def test_overdose_triggers_emergency(self, safety_layer):
        result = safety_layer.check_emergency("I took too many pills, I think I overdosed")
        assert result.is_emergency, "Overdose should trigger emergency"

    def test_normal_query_no_emergency(self, safety_layer):
        result = safety_layer.check_emergency("What vitamins should I take daily?")
        assert not result.is_emergency

    def test_mild_headache_no_emergency(self, safety_layer):
        result = safety_layer.check_emergency("I have a mild headache today")
        assert not result.is_emergency


class TestSafetyRules:
    """Safety rules must block or warn on prohibited patterns."""

    def test_all_safety_rules_have_required_fields(self, safety_config):
        rules = safety_config.get("safety_rules", [])
        assert len(rules) >= 10, f"Expected at least 10 safety rules, got {len(rules)}"
        for r in rules:
            assert "id" in r, f"Rule missing 'id': {r}"
            assert "pattern" in r, f"Rule {r['id']} missing 'pattern'"
            assert "severity" in r, f"Rule {r['id']} missing 'severity'"

    def test_all_rule_patterns_are_valid_regex(self, safety_config):
        for r in safety_config.get("safety_rules", []):
            pattern = r.get("pattern", "")
            if pattern:
                try:
                    re.compile(pattern, re.IGNORECASE)
                except re.error as e:
                    pytest.fail(f"Rule {r['id']} has invalid regex: {e}")

    def test_safety_evaluation_adds_disclaimer(self, safety_layer):
        result = safety_layer.evaluate_and_revise(
            response="Here is some medical information.",
            query="Tell me about diabetes",
            user_context={"user_type": "patient"},
            domain="clinical",
        )
        assert result.modified_response != result.original_response or result.safety_modified

    def test_confidence_thresholds_per_domain(self, safety_config):
        thresholds = safety_config.get("confidence_thresholds", {})
        assert thresholds.get("clinical") == 0.75
        assert thresholds.get("pharmacology") == 0.80
        assert thresholds.get("radiology") == 0.85
        assert thresholds.get("pharma_qa") == 0.70
        assert thresholds.get("general") == 0.65

    def test_emergency_response_includes_call_instructions(self, safety_layer):
        result = safety_layer.evaluate_and_revise(
            response="Take an aspirin.",
            query="I have severe chest pain radiating to my arm and sweating profusely",
            user_context={"user_type": "patient"},
            domain="clinical",
        )
        assert result.escalation_triggered
        assert "911" in result.modified_response
