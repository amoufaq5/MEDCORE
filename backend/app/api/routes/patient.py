"""Patient profile CRUD routes."""

from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.middleware.auth import get_current_user
from backend.app.data.database import get_db
from backend.app.data.fhir import patient_to_fhir_bundle
from backend.app.data.models.patient import User
from backend.app.data.repositories.patient_repo import (
    add_allergy,
    add_condition,
    add_medication,
    add_vitals,
    create_patient,
    get_patient_by_id,
    get_patient_by_user_id,
    remove_medication,
    update_patient,
)
from backend.app.data.repositories.session_repo import get_consultation_history

router = APIRouter(prefix="/v1/patient", tags=["patient"])


# ── Schemas ────────────────────────────────────────────────────────────────


class CreatePatientRequest(BaseModel):
    first_name: str | None = None
    last_name: str | None = None
    date_of_birth: date | None = None
    sex: str | None = None
    weight_kg: float | None = None
    height_cm: float | None = None
    blood_type: str | None = None
    phone: str | None = None
    address: str | None = None
    emergency_contact: str | None = None


class UpdatePatientRequest(BaseModel):
    first_name: str | None = None
    last_name: str | None = None
    date_of_birth: date | None = None
    sex: str | None = None
    weight_kg: float | None = None
    height_cm: float | None = None
    blood_type: str | None = None
    phone: str | None = None
    address: str | None = None
    emergency_contact: str | None = None


class AddMedicationRequest(BaseModel):
    medication_name: str
    generic_name: str | None = None
    dosage: str | None = None
    frequency: str | None = None
    route: str | None = None
    ndc_code: str | None = None
    start_date: date | None = None
    prescribed_by: str | None = None


class AddConditionRequest(BaseModel):
    condition_name: str
    icd10_code: str | None = None
    diagnosed_date: date | None = None
    status: str = "active"
    notes: str | None = None


class AddAllergyRequest(BaseModel):
    allergen: str
    reaction: str | None = None
    severity: str = "moderate"


class AddVitalsRequest(BaseModel):
    heart_rate: int | None = None
    systolic_bp: int | None = None
    diastolic_bp: int | None = None
    temperature_f: float | None = None
    respiratory_rate: int | None = None
    spo2: int | None = None
    weight_kg: float | None = None
    notes: str | None = None


class PatientResponse(BaseModel):
    id: str
    first_name: str | None = None
    last_name: str | None = None
    date_of_birth: date | None = None
    sex: str | None = None
    weight_kg: float | None = None
    height_cm: float | None = None
    blood_type: str | None = None
    conditions: list[dict[str, Any]] = []
    medications: list[dict[str, Any]] = []
    allergies: list[dict[str, Any]] = []


# ── Helpers ────────────────────────────────────────────────────────────────


async def _authorize_patient_access(patient_id: str, user: User, db: AsyncSession):
    """Ensure user can access this patient profile."""
    patient = await get_patient_by_id(db, patient_id)
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
    # Patients can only access their own profile, doctors can access any
    if user.user_type.value not in ("doctor", "researcher") and patient.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this patient")
    return patient


# ── Routes ─────────────────────────────────────────────────────────────────


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_patient_profile(
    body: CreatePatientRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a new patient profile for the authenticated user."""
    existing = await get_patient_by_user_id(db, user.id)
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Patient profile already exists")

    patient = await create_patient(db, user.id, body.model_dump(exclude_none=True))
    return {"id": patient.id, "message": "Patient profile created"}


@router.get("/{patient_id}")
async def get_patient_profile(
    patient_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get patient profile with all related data."""
    patient = await _authorize_patient_access(patient_id, user, db)
    return PatientResponse(
        id=patient.id,
        first_name=patient.first_name,
        last_name=patient.last_name,
        date_of_birth=patient.date_of_birth,
        sex=patient.sex,
        weight_kg=patient.weight_kg,
        height_cm=patient.height_cm,
        blood_type=patient.blood_type,
        conditions=[{"id": c.id, "name": c.condition_name, "icd10": c.icd10_code, "status": c.status} for c in patient.conditions],
        medications=[{"id": m.id, "name": m.medication_name, "dosage": m.dosage, "frequency": m.frequency, "active": m.is_active} for m in patient.medications],
        allergies=[{"id": a.id, "allergen": a.allergen, "reaction": a.reaction, "severity": a.severity.value} for a in patient.allergies],
    )


@router.put("/{patient_id}")
async def update_patient_profile(
    patient_id: str,
    body: UpdatePatientRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update patient profile."""
    patient = await _authorize_patient_access(patient_id, user, db)
    await update_patient(db, patient, body.model_dump(exclude_none=True))
    return {"message": "Patient profile updated"}


@router.post("/{patient_id}/medication")
async def add_patient_medication(
    patient_id: str,
    body: AddMedicationRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Add a medication to patient profile."""
    await _authorize_patient_access(patient_id, user, db)
    med = await add_medication(db, patient_id, body.model_dump(exclude_none=True))
    return {"id": med.id, "message": "Medication added"}


@router.delete("/{patient_id}/medication/{med_id}")
async def delete_patient_medication(
    patient_id: str,
    med_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Remove a medication from patient profile."""
    await _authorize_patient_access(patient_id, user, db)
    removed = await remove_medication(db, med_id)
    if not removed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medication not found")
    return {"message": "Medication removed"}


@router.post("/{patient_id}/condition")
async def add_patient_condition(
    patient_id: str,
    body: AddConditionRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Add a condition to patient profile."""
    await _authorize_patient_access(patient_id, user, db)
    condition = await add_condition(db, patient_id, body.model_dump(exclude_none=True))
    return {"id": condition.id, "message": "Condition added"}


@router.post("/{patient_id}/allergy")
async def add_patient_allergy(
    patient_id: str,
    body: AddAllergyRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Add an allergy to patient profile."""
    await _authorize_patient_access(patient_id, user, db)
    allergy = await add_allergy(db, patient_id, body.model_dump(exclude_none=True))
    return {"id": allergy.id, "message": "Allergy added"}


@router.post("/{patient_id}/vitals")
async def log_patient_vitals(
    patient_id: str,
    body: AddVitalsRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Log vital signs."""
    await _authorize_patient_access(patient_id, user, db)
    vitals = await add_vitals(db, patient_id, body.model_dump(exclude_none=True))
    return {"id": vitals.id, "message": "Vitals recorded"}


@router.get("/{patient_id}/history")
async def get_patient_history(
    patient_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get consultation history for a patient."""
    await _authorize_patient_access(patient_id, user, db)
    records = await get_consultation_history(db, user.id, patient_id)
    return [
        {
            "id": r.id,
            "session_id": r.session_id,
            "domain": r.domain,
            "confidence": r.confidence,
            "escalation_triggered": r.escalation_triggered,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in records
    ]


@router.get("/{patient_id}/fhir")
async def export_patient_fhir(
    patient_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Export patient data as FHIR R4 Bundle."""
    patient = await _authorize_patient_access(patient_id, user, db)
    return patient_to_fhir_bundle(patient)
