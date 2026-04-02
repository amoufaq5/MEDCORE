"""Main inference orchestrator — works in remote endpoint or local model mode."""

import time
import uuid
from dataclasses import dataclass, field
from typing import Any, AsyncGenerator

import httpx
import structlog

from backend.app.config import get_settings
from backend.app.engine.chain_of_thought import build_inference_prompt, parse_model_response
from backend.app.engine.moe_router import RouterDecision, get_router
from backend.app.engine.uncertainty import estimate_confidence
from backend.app.safety.constitutional_ai import get_safety_layer

logger = structlog.get_logger(__name__)
settings = get_settings()


@dataclass
class InferenceResponse:
    response_id: str
    response_text: str
    domain: str
    confidence: float
    confidence_level: str
    chain_of_thought: str | None = None
    escalation_triggered: bool = False
    escalation_type: str | None = None
    escalation_message: str | None = None
    safety_modified: bool = False
    processing_time_ms: int = 0
    sources: list[str] = field(default_factory=list)
    router_decision: RouterDecision | None = None


class InferenceEngine:
    """Main inference engine. Supports remote endpoint (Mac dev) and local model (GPU server)."""

    def __init__(self):
        self._router = get_router()
        self._safety = get_safety_layer()
        self._http_client: httpx.AsyncClient | None = None
        self._local_model = None
        self._local_tokenizer = None

    async def _get_http_client(self) -> httpx.AsyncClient:
        if self._http_client is None:
            self._http_client = httpx.AsyncClient(timeout=60.0)
        return self._http_client

    async def run(
        self,
        query: str,
        session_id: str,
        user_type: str = "patient",
        patient_context: dict[str, Any] | None = None,
        conversation_history: list[dict[str, str]] | None = None,
        image_data: str | None = None,
        image_modality: str | None = None,
        include_cot: bool = False,
    ) -> InferenceResponse:
        """Run the full inference pipeline."""
        start_time = time.time()
        response_id = str(uuid.uuid4())

        # Step 1: Route the query
        router_decision = self._router.route(
            query=query,
            user_type=user_type,
            has_image=image_data is not None,
            patient_context=patient_context,
        )

        # Step 2: Emergency handling — return immediately
        if router_decision.is_emergency:
            processing_ms = int((time.time() - start_time) * 1000)
            return InferenceResponse(
                response_id=response_id,
                response_text=router_decision.escalation_message or "Please seek immediate medical attention.",
                domain="clinical",
                confidence=1.0,
                confidence_level="HIGH",
                escalation_triggered=True,
                escalation_type=router_decision.emergency_type,
                escalation_message=router_decision.escalation_message,
                processing_time_ms=processing_ms,
                router_decision=router_decision,
            )

        domain = router_decision.primary_expert

        # Step 3: Build prompt
        messages = build_inference_prompt(
            query=query,
            patient_context=patient_context,
            conversation_history=conversation_history,
            domain=domain,
            user_type=user_type,
        )

        # Step 4: Generate response
        if settings.USE_LOCAL_MODEL:
            raw_response = await self._run_local(messages)
        else:
            raw_response = await self._run_remote(messages)

        # Step 5: Parse response
        parsed = parse_model_response(raw_response)
        main_text = parsed["main_text"] or raw_response
        reasoning = parsed["reasoning"]
        sources_str = parsed["sources"]
        sources = [s.strip() for s in sources_str.split(",") if s.strip()] if sources_str else []

        # Step 6: Safety evaluation
        safety_result = self._safety.evaluate_and_revise(
            response=main_text,
            query=query,
            user_context={"user_type": user_type, **(patient_context or {})},
            domain=domain,
        )

        # Step 7: Confidence estimation
        uncertainty = estimate_confidence(
            response_text=safety_result.modified_response,
            router_confidence=router_decision.confidence,
            domain=domain,
            has_patient_context=patient_context is not None,
        )

        # Step 8: Check confidence threshold
        if not self._safety.check_confidence(uncertainty.confidence, domain):
            low_conf_response = self._safety.get_low_confidence_response(domain, query)
            safety_result.modified_response = low_conf_response
            safety_result.safety_modified = True

        processing_ms = int((time.time() - start_time) * 1000)

        return InferenceResponse(
            response_id=response_id,
            response_text=safety_result.modified_response,
            domain=domain,
            confidence=uncertainty.confidence,
            confidence_level=uncertainty.confidence_level,
            chain_of_thought=reasoning if include_cot else None,
            escalation_triggered=safety_result.escalation_triggered,
            escalation_type=safety_result.escalation_type,
            escalation_message=safety_result.escalation_message,
            safety_modified=safety_result.safety_modified,
            processing_time_ms=processing_ms,
            sources=sources,
            router_decision=router_decision,
        )

    async def run_stream(
        self,
        query: str,
        session_id: str,
        user_type: str = "patient",
        patient_context: dict[str, Any] | None = None,
        conversation_history: list[dict[str, str]] | None = None,
    ) -> AsyncGenerator[str, None]:
        """Stream inference response via SSE."""
        # For streaming, we first get the full response, then stream it
        # A production implementation would stream from the model directly
        result = await self.run(
            query=query,
            session_id=session_id,
            user_type=user_type,
            patient_context=patient_context,
            conversation_history=conversation_history,
        )

        # Stream response token by token (simulate for MVP)
        import json

        # Send metadata first
        meta = {
            "type": "meta",
            "response_id": result.response_id,
            "domain": result.domain,
            "confidence": result.confidence,
            "confidence_level": result.confidence_level,
            "escalation_triggered": result.escalation_triggered,
        }
        yield f"data: {json.dumps(meta)}\n\n"

        # Stream text in chunks
        words = result.response_text.split(" ")
        for i in range(0, len(words), 3):
            chunk = " ".join(words[i : i + 3])
            yield f"data: {json.dumps({'type': 'text', 'content': chunk + ' '})}\n\n"

        # Send completion
        yield f"data: {json.dumps({'type': 'done', 'processing_time_ms': result.processing_time_ms})}\n\n"

    async def _run_remote(self, messages: list[dict[str, str]]) -> str:
        """Call remote model endpoint."""
        endpoint = settings.MODEL_INFERENCE_ENDPOINT
        if not endpoint:
            logger.warning("no_model_endpoint_configured")
            return self._fallback_response(messages)

        client = await self._get_http_client()
        headers = {}
        if settings.MODEL_API_KEY:
            headers["Authorization"] = f"Bearer {settings.MODEL_API_KEY}"

        try:
            response = await client.post(
                endpoint,
                json={"messages": messages, "max_tokens": 2048, "temperature": 0.3},
                headers=headers,
            )
            response.raise_for_status()
            data = response.json()

            # Handle common response formats
            if "choices" in data:
                return data["choices"][0]["message"]["content"]
            elif "output" in data:
                return data["output"]
            elif "response" in data:
                return data["response"]
            else:
                return str(data)
        except Exception as e:
            logger.error("remote_inference_failed", error=str(e))
            return self._fallback_response(messages)

    async def _run_local(self, messages: list[dict[str, str]]) -> str:
        """Run inference on local model. Requires GPU and model weights."""
        if self._local_model is None:
            raise NotImplementedError(
                "Local model not loaded. Set USE_LOCAL_MODEL=false to use remote endpoint, "
                "or ensure model weights are available at MODEL_PATH and GPU is accessible."
            )

        # This would be implemented after training:
        # prompt = self._local_tokenizer.apply_chat_template(messages, tokenize=False)
        # inputs = self._local_tokenizer(prompt, return_tensors="pt").to("cuda")
        # outputs = self._local_model.generate(**inputs, max_new_tokens=2048, temperature=0.3)
        # return self._local_tokenizer.decode(outputs[0], skip_special_tokens=True)
        raise NotImplementedError("Local model inference not yet available")

    def _fallback_response(self, messages: list[dict[str, str]]) -> str:
        """Provide a safe fallback when model endpoint is unavailable."""
        query = messages[-1]["content"] if messages else ""
        return (
            "I apologize, but I'm currently unable to process your medical query due to a temporary "
            "service issue. For any urgent medical concerns, please contact your healthcare provider "
            "or call emergency services. Please try again in a few minutes."
        )

    async def close(self) -> None:
        """Clean up resources."""
        if self._http_client:
            await self._http_client.aclose()
            self._http_client = None


# Singleton
_engine: InferenceEngine | None = None


def get_engine() -> InferenceEngine:
    global _engine
    if _engine is None:
        _engine = InferenceEngine()
    return _engine
