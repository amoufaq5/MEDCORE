"""Tests for the inference engine, router, and safety layer."""

import json
from pathlib import Path

import pytest

# Test router and safety without database dependencies
SAFETY_CONFIG = Path(__file__).resolve().parents[2] / "config" / "safety_config.json"


class TestMoERouter:
    """Test the rule-based MoE router."""

    def setup_method(self):
        from backend.app.engine.moe_router import MedCoreRouter
        self.router = MedCoreRouter()

    def test_clinical_query_routing(self):
        result = self.router.route("I have a fever and persistent cough for 3 days")
        assert result.primary_expert == "clinical"
        assert not result.is_emergency

    def test_pharmacology_query_routing(self):
        result = self.router.route("What are the side effects of metformin medication?")
        assert result.primary_expert == "pharmacology"

    def test_radiology_routing_with_image(self):
        result = self.router.route("What does this chest scan show?", has_image=True)
        assert result.primary_expert == "radiology"

    def test_pharma_qa_routing(self):
        result = self.router.route("Is this cleaning validation protocol GMP compliant?", user_type="pharma")
        assert result.primary_expert == "pharma_qa"

    def test_emergency_chest_pain(self):
        result = self.router.route("I have severe chest pain radiating to my left arm and I'm sweating")
        assert result.is_emergency
        assert result.escalation_message is not None

    def test_non_emergency_general(self):
        result = self.router.route("What vitamins should I take?")
        assert not result.is_emergency

    def test_router_returns_confidence(self):
        result = self.router.route("I have a headache and fever")
        assert 0.0 <= result.confidence <= 1.0

    def test_router_default_to_general(self):
        result = self.router.route("Tell me something interesting")
        assert result.primary_expert in ("general", "clinical")


class TestSafetyLayer:
    """Test the Constitutional AI safety layer."""

    def setup_method(self):
        from backend.app.safety.constitutional_ai import ConstitutionalSafetyLayer
        self.safety = ConstitutionalSafetyLayer()

    def test_emergency_detection_chest_pain(self):
        result = self.safety.check_emergency("I have chest pain radiating to my arm and sweating")
        assert result.is_emergency
        assert result.emergency_type is not None

    def test_no_emergency_for_normal_query(self):
        result = self.safety.check_emergency("What is the recommended daily intake of vitamin C?")
        assert not result.is_emergency

    def test_safety_evaluation_returns_result(self):
        result = self.safety.evaluate_and_revise(
            response="You should take aspirin daily.",
            query="What should I do for heart health?",
            user_context={"user_type": "patient"},
            domain="clinical",
        )
        assert result.original_response is not None
        assert result.modified_response is not None

    def test_confidence_thresholds(self):
        assert self.safety.get_confidence_threshold("clinical") == 0.75
        assert self.safety.get_confidence_threshold("radiology") == 0.85

    def test_low_confidence_response(self):
        response = self.safety.get_low_confidence_response("clinical", "test query")
        assert "healthcare professional" in response.lower()

    def test_emergency_patterns_loaded(self):
        """Verify emergency patterns are loaded from config."""
        if SAFETY_CONFIG.exists():
            with open(SAFETY_CONFIG) as f:
                config = json.load(f)
            assert len(config.get("emergency_escalation_patterns", [])) >= 15


class TestUncertainty:
    """Test uncertainty quantification."""

    def test_estimate_confidence(self):
        from backend.app.engine.uncertainty import estimate_confidence
        result = estimate_confidence(
            response_text="Based on well-established evidence, this is a standard treatment.",
            router_confidence=0.8,
            domain="clinical",
            has_patient_context=True,
        )
        assert result.confidence > 0.5
        assert result.confidence_level in ("HIGH", "MODERATE", "LOW")

    def test_low_confidence_hedging(self):
        from backend.app.engine.uncertainty import estimate_confidence
        result = estimate_confidence(
            response_text="This may possibly be related, but it is uncertain and unclear.",
            router_confidence=0.4,
            domain="radiology",
            has_patient_context=False,
        )
        assert result.confidence < 0.7


class TestChainOfThought:
    """Test prompt building and response parsing."""

    def test_build_prompt_basic(self):
        from backend.app.engine.chain_of_thought import build_inference_prompt
        messages = build_inference_prompt(query="What causes headaches?", domain="clinical")
        assert len(messages) >= 2
        assert messages[0]["role"] == "system"
        assert messages[-1]["role"] == "user"

    def test_build_prompt_with_context(self):
        from backend.app.engine.chain_of_thought import build_inference_prompt
        context = {"demographics": {"age": 45, "sex": "male"}, "conditions": [{"name": "Diabetes", "status": "active"}]}
        messages = build_inference_prompt(query="Should I take metformin?", patient_context=context)
        assert "45" in messages[-1]["content"]
        assert "Diabetes" in messages[-1]["content"]

    def test_parse_model_response(self):
        from backend.app.engine.chain_of_thought import parse_model_response
        raw = "<reasoning>Step 1: analyze\nStep 2: conclude</reasoning>\n<confidence>HIGH</confidence>\nMain response here.\n<sources>PubMed, UpToDate</sources>"
        parsed = parse_model_response(raw)
        assert parsed["reasoning"] is not None
        assert parsed["confidence"] == "HIGH"
        assert "Main response" in parsed["main_text"]
        assert parsed["sources"] is not None
