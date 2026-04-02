"""Main inference endpoint — /v1/query."""

import enum
import hashlib
from typing import Optional

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.middleware.auth import get_current_user
from backend.app.data.database import get_db
from backend.app.data.models.patient import User
from backend.app.data.repositories.patient_repo import build_patient_context, get_patient_by_id
from backend.app.data.repositories.session_repo import create_consultation_record
from backend.app.data.session_manager import append_to_history, get_conversation_history
from backend.app.engine.inference import get_engine
from backend.app.safety.audit_logger import hash_query, log_inference_audit

router = APIRouter(prefix="/v1/query", tags=["query"])


# ── Enums & Schemas ───────────────────────────────────────────────────────


class MedicalDomain(str, enum.Enum):
    CLINICAL = "clinical"
    PHARMACOLOGY = "pharmacology"
    RADIOLOGY = "radiology"
    PHARMA_QA = "pharma_qa"
    GENERAL = "general"


class ImageModality(str, enum.Enum):
    XRAY = "xray"
    CT = "ct"
    MRI = "mri"
    ULTRASOUND = "ultrasound"


class QueryRequest(BaseModel):
    query: str
    session_id: str
    user_type: str = "patient"
    patient_id: Optional[str] = None
    image_data: Optional[str] = None
    image_modality: Optional[ImageModality] = None
    include_cot: bool = False
    stream: bool = False


class QueryResponse(BaseModel):
    response_id: str
    response_text: str
    domain: str
    confidence: float
    confidence_level: str
    chain_of_thought: Optional[str] = None
    escalation_triggered: bool = False
    escalation_type: Optional[str] = None
    escalation_message: Optional[str] = None
    safety_modified: bool = False
    processing_time_ms: int = 0
    session_id: str = ""
    sources: list[str] = []


# ── Route ──────────────────────────────────────────────────────────────────


@router.post("", response_model=QueryResponse)
async def process_query(
    body: QueryRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Process a medical query through the inference pipeline."""
    # Load patient context if provided
    patient_context = None
    if body.patient_id:
        patient = await get_patient_by_id(db, body.patient_id)
        if patient:
            patient_context = build_patient_context(patient)

    # Load conversation history
    history = await get_conversation_history(body.session_id)

    # Run inference engine
    engine = get_engine()

    if body.stream:
        return StreamingResponse(
            engine.run_stream(
                query=body.query,
                session_id=body.session_id,
                user_type=user.user_type.value,
                patient_context=patient_context,
                conversation_history=history,
            ),
            media_type="text/event-stream",
        )

    result = await engine.run(
        query=body.query,
        session_id=body.session_id,
        user_type=user.user_type.value,
        patient_context=patient_context,
        conversation_history=history,
        image_data=body.image_data,
        image_modality=body.image_modality.value if body.image_modality else None,
        include_cot=body.include_cot,
    )

    # Save to conversation history
    await append_to_history(body.session_id, "user", body.query)
    await append_to_history(body.session_id, "assistant", result.response_text)

    # Save consultation record
    await create_consultation_record(db, {
        "user_id": user.id,
        "patient_id": body.patient_id,
        "session_id": body.session_id,
        "query_hash": hash_query(body.query),
        "response_id": result.response_id,
        "domain": result.domain,
        "confidence": result.confidence,
        "confidence_level": result.confidence_level,
        "escalation_triggered": result.escalation_triggered,
        "escalation_type": result.escalation_type,
        "safety_modified": result.safety_modified,
        "processing_time_ms": result.processing_time_ms,
    })

    # Audit log
    ip = request.client.host if request.client else None
    await log_inference_audit(
        user_id=user.id,
        session_id=body.session_id,
        user_type=user.user_type.value,
        query=body.query,
        response_id=result.response_id,
        domain=result.domain,
        confidence=result.confidence,
        escalation_triggered=result.escalation_triggered,
        safety_modified=result.safety_modified,
        ip_address=ip,
        processing_time_ms=result.processing_time_ms,
    )

    return QueryResponse(
        response_id=result.response_id,
        response_text=result.response_text,
        domain=result.domain,
        confidence=result.confidence,
        confidence_level=result.confidence_level,
        chain_of_thought=result.chain_of_thought,
        escalation_triggered=result.escalation_triggered,
        escalation_type=result.escalation_type,
        escalation_message=result.escalation_message,
        safety_modified=result.safety_modified,
        processing_time_ms=result.processing_time_ms,
        session_id=body.session_id,
        sources=result.sources,
    )
