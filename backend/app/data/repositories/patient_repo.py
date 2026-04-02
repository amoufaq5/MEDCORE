"""Patient data access layer."""

from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.data.models.patient import (
    Patient,
    PatientAllergy,
    PatientCondition,
    PatientMedication,
    PatientVitals,
)


async def create_patient(db: AsyncSession, user_id: str, data: dict[str, Any]) -> Patient:
    """Create a new patient profile."""
    patient = Patient(user_id=user_id, **data)
    db.add(patient)
    await db.flush()
    await db.refresh(patient)
    return patient


async def get_patient_by_id(db: AsyncSession, patient_id: str) -> Patient | None:
    """Get patient with all related data loaded."""
    result = await db.execute(
        select(Patient)
        .where(Patient.id == patient_id)
        .options(
            selectinload(Patient.conditions),
            selectinload(Patient.medications),
            selectinload(Patient.allergies),
            selectinload(Patient.vitals),
        )
    )
    return result.scalar_one_or_none()


async def get_patient_by_user_id(db: AsyncSession, user_id: str) -> Patient | None:
    """Get patient profile by user ID."""
    result = await db.execute(
        select(Patient)
        .where(Patient.user_id == user_id)
        .options(
            selectinload(Patient.conditions),
            selectinload(Patient.medications),
            selectinload(Patient.allergies),
            selectinload(Patient.vitals),
        )
    )
    return result.scalar_one_or_none()


async def update_patient(db: AsyncSession, patient: Patient, data: dict[str, Any]) -> Patient:
    """Update patient profile fields."""
    for key, value in data.items():
        if hasattr(patient, key) and value is not None:
            setattr(patient, key, value)
    await db.flush()
    await db.refresh(patient)
    return patient


async def add_medication(db: AsyncSession, patient_id: str, data: dict[str, Any]) -> PatientMedication:
    """Add a medication to patient profile."""
    med = PatientMedication(patient_id=patient_id, **data)
    db.add(med)
    await db.flush()
    await db.refresh(med)
    return med


async def remove_medication(db: AsyncSession, medication_id: str) -> bool:
    """Remove a medication by ID."""
    result = await db.execute(select(PatientMedication).where(PatientMedication.id == medication_id))
    med = result.scalar_one_or_none()
    if med:
        await db.delete(med)
        return True
    return False


async def add_condition(db: AsyncSession, patient_id: str, data: dict[str, Any]) -> PatientCondition:
    """Add a condition to patient profile."""
    condition = PatientCondition(patient_id=patient_id, **data)
    db.add(condition)
    await db.flush()
    await db.refresh(condition)
    return condition


async def add_allergy(db: AsyncSession, patient_id: str, data: dict[str, Any]) -> PatientAllergy:
    """Add an allergy to patient profile."""
    allergy = PatientAllergy(patient_id=patient_id, **data)
    db.add(allergy)
    await db.flush()
    await db.refresh(allergy)
    return allergy


async def add_vitals(db: AsyncSession, patient_id: str, data: dict[str, Any]) -> PatientVitals:
    """Add vital signs entry."""
    vitals = PatientVitals(patient_id=patient_id, **data)
    db.add(vitals)
    await db.flush()
    await db.refresh(vitals)
    return vitals


def build_patient_context(patient: Patient) -> dict[str, Any]:
    """Build clinical context dict from patient profile for injection into inference prompts."""
    context: dict[str, Any] = {
        "patient_id": patient.id,
        "demographics": {},
        "conditions": [],
        "medications": [],
        "allergies": [],
        "latest_vitals": None,
    }

    if patient.date_of_birth:
        age = (date.today() - patient.date_of_birth).days // 365
        context["demographics"]["age"] = age
    if patient.sex:
        context["demographics"]["sex"] = patient.sex
    if patient.weight_kg:
        context["demographics"]["weight_kg"] = patient.weight_kg
    if patient.height_cm:
        context["demographics"]["height_cm"] = patient.height_cm
    if patient.blood_type:
        context["demographics"]["blood_type"] = patient.blood_type

    for c in patient.conditions:
        context["conditions"].append({
            "name": c.condition_name,
            "icd10": c.icd10_code,
            "status": c.status,
        })

    for m in patient.medications:
        if m.is_active:
            context["medications"].append({
                "name": m.medication_name,
                "generic": m.generic_name,
                "dosage": m.dosage,
                "frequency": m.frequency,
            })

    for a in patient.allergies:
        context["allergies"].append({
            "allergen": a.allergen,
            "reaction": a.reaction,
            "severity": a.severity.value if a.severity else None,
        })

    if patient.vitals:
        v = patient.vitals[0]
        context["latest_vitals"] = {
            "heart_rate": v.heart_rate,
            "systolic_bp": v.systolic_bp,
            "diastolic_bp": v.diastolic_bp,
            "temperature_f": v.temperature_f,
            "respiratory_rate": v.respiratory_rate,
            "spo2": v.spo2,
            "recorded_at": v.recorded_at.isoformat() if v.recorded_at else None,
        }

    return context
