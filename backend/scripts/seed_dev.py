"""Seed development database with test users and sample patient data."""

import asyncio
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.app.api.middleware.auth import hash_password
from backend.app.config import get_settings
from backend.app.data.database import async_session_factory, engine
from backend.app.data.models.patient import (
    AllergySeverity,
    Base,
    Patient,
    PatientAllergy,
    PatientCondition,
    PatientMedication,
    PatientVitals,
    User,
    UserType,
    EncryptedString,
)

settings = get_settings()


async def seed():
    # Set encryption key if available
    if settings.PHI_ENCRYPTION_KEY:
        EncryptedString.set_key(settings.PHI_ENCRYPTION_KEY)

    # Create tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session_factory() as db:
        # Check if already seeded
        from sqlalchemy import select
        result = await db.execute(select(User).limit(1))
        if result.scalar_one_or_none():
            print("Database already seeded. Skipping.")
            return

        # 1. Test patient user
        patient_user = User(
            email="patient@test.com",
            password_hash=hash_password("Test1234!"),
            user_type=UserType.PATIENT,
        )
        db.add(patient_user)
        await db.flush()
        await db.refresh(patient_user)

        # 2. Test doctor user
        doctor_user = User(
            email="doctor@test.com",
            password_hash=hash_password("Test1234!"),
            user_type=UserType.DOCTOR,
        )
        db.add(doctor_user)

        # 3. Test pharma user
        pharma_user = User(
            email="pharma@test.com",
            password_hash=hash_password("Test1234!"),
            user_type=UserType.PHARMA,
        )
        db.add(pharma_user)
        await db.flush()

        # Create sample patient profile
        patient = Patient(
            user_id=patient_user.id,
            first_name="Jane",
            last_name="Doe",
            sex="female",
            weight_kg=68.0,
            height_cm=165.0,
            blood_type="O+",
        )
        db.add(patient)
        await db.flush()
        await db.refresh(patient)

        # Add conditions
        db.add(PatientCondition(
            patient_id=patient.id,
            condition_name="Type 2 Diabetes Mellitus",
            icd10_code="E11.9",
            status="active",
        ))
        db.add(PatientCondition(
            patient_id=patient.id,
            condition_name="Essential Hypertension",
            icd10_code="I10",
            status="active",
        ))

        # Add medications
        db.add(PatientMedication(
            patient_id=patient.id,
            medication_name="Metformin",
            generic_name="metformin hydrochloride",
            dosage="500mg",
            frequency="twice daily",
            route="oral",
            is_active=True,
        ))
        db.add(PatientMedication(
            patient_id=patient.id,
            medication_name="Lisinopril",
            generic_name="lisinopril",
            dosage="10mg",
            frequency="once daily",
            route="oral",
            is_active=True,
        ))

        # Add allergies
        db.add(PatientAllergy(
            patient_id=patient.id,
            allergen="Penicillin",
            reaction="Hives and swelling",
            severity=AllergySeverity.SEVERE,
        ))
        db.add(PatientAllergy(
            patient_id=patient.id,
            allergen="Sulfa drugs",
            reaction="Skin rash",
            severity=AllergySeverity.MODERATE,
        ))

        # Add vitals
        db.add(PatientVitals(
            patient_id=patient.id,
            heart_rate=78,
            systolic_bp=138,
            diastolic_bp=88,
            temperature_f=98.6,
            respiratory_rate=16,
            spo2=97,
            weight_kg=68.0,
        ))

        await db.commit()
        print("Seeded 3 users, 1 patient profile with conditions, medications, allergies, and vitals.")


if __name__ == "__main__":
    asyncio.run(seed())
