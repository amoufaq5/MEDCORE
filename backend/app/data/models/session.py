"""MongoDB document models for sessions and documents."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ClinicalSession(BaseModel):
    """Full conversation history per session — stored in MongoDB."""

    session_id: str
    patient_id: str | None = None
    user_id: str
    user_type: str
    messages: list[dict[str, Any]] = Field(default_factory=list)
    domain_history: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    is_active: bool = True


class PharmaDocument(BaseModel):
    """Uploaded GMP document with analysis results — stored in MongoDB."""

    document_id: str
    user_id: str
    filename: str
    document_type: str
    facility_name: str | None = None
    facility_location: str | None = None
    file_size_bytes: int = 0
    extracted_text: str = ""
    analysis_result: dict[str, Any] | None = None
    compliance_score: float | None = None
    findings: list[dict[str, Any]] = Field(default_factory=list)
    status: str = "pending"  # pending, processing, completed, failed
    created_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: datetime | None = None


class DrugInteractionCache(BaseModel):
    """Cached drug interaction lookup — stored in MongoDB with TTL."""

    drug_a: str
    drug_b: str
    interaction_type: str | None = None
    severity: str | None = None
    description: str = ""
    sources: list[str] = Field(default_factory=list)
    cached_at: datetime = Field(default_factory=datetime.utcnow)
