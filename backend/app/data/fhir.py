"""FHIR R4 serialization for patient data."""

from datetime import datetime
from typing import Any

from backend.app.data.models.patient import Patient, PatientCondition, PatientMedication, PatientVitals


def patient_to_fhir(patient: Patient) -> dict[str, Any]:
    """Serialize a Patient SQLAlchemy model to FHIR R4 Patient resource."""
    resource: dict[str, Any] = {
        "resourceType": "Patient",
        "id": patient.id,
        "meta": {
            "lastUpdated": patient.updated_at.isoformat() if patient.updated_at else datetime.utcnow().isoformat(),
        },
        "active": True,
        "name": [],
        "gender": _map_sex_to_fhir(patient.sex),
    }

    if patient.first_name or patient.last_name:
        name_entry: dict[str, Any] = {"use": "official"}
        if patient.last_name:
            name_entry["family"] = patient.last_name
        if patient.first_name:
            name_entry["given"] = [patient.first_name]
        resource["name"].append(name_entry)

    if patient.date_of_birth:
        resource["birthDate"] = patient.date_of_birth.isoformat()

    if patient.phone:
        resource["telecom"] = [{"system": "phone", "value": patient.phone, "use": "mobile"}]

    if patient.address:
        resource["address"] = [{"use": "home", "text": patient.address}]

    return resource


def condition_to_fhir(condition: PatientCondition, patient_id: str) -> dict[str, Any]:
    """Serialize a PatientCondition to FHIR R4 Condition resource."""
    resource: dict[str, Any] = {
        "resourceType": "Condition",
        "id": condition.id,
        "subject": {"reference": f"Patient/{patient_id}"},
        "code": {
            "text": condition.condition_name,
        },
        "clinicalStatus": {
            "coding": [
                {
                    "system": "http://terminology.hl7.org/CodeSystem/condition-clinical",
                    "code": condition.status if condition.status in ("active", "recurrence", "relapse", "inactive", "remission", "resolved") else "active",
                }
            ]
        },
    }

    if condition.icd10_code:
        resource["code"]["coding"] = [
            {
                "system": "http://hl7.org/fhir/sid/icd-10-cm",
                "code": condition.icd10_code,
                "display": condition.condition_name,
            }
        ]

    if condition.diagnosed_date:
        resource["onsetDateTime"] = condition.diagnosed_date.isoformat()

    return resource


def medication_to_fhir(medication: PatientMedication, patient_id: str) -> dict[str, Any]:
    """Serialize a PatientMedication to FHIR R4 MedicationStatement resource."""
    resource: dict[str, Any] = {
        "resourceType": "MedicationStatement",
        "id": medication.id,
        "status": "active" if medication.is_active else "completed",
        "subject": {"reference": f"Patient/{patient_id}"},
        "medicationCodeableConcept": {
            "text": medication.medication_name,
        },
    }

    if medication.generic_name:
        resource["medicationCodeableConcept"]["coding"] = [
            {"display": medication.generic_name}
        ]

    if medication.ndc_code:
        resource["medicationCodeableConcept"].setdefault("coding", []).append(
            {"system": "http://hl7.org/fhir/sid/ndc", "code": medication.ndc_code}
        )

    dosage: dict[str, Any] = {}
    if medication.dosage:
        dosage["text"] = medication.dosage
    if medication.frequency:
        dosage["timing"] = {"code": {"text": medication.frequency}}
    if medication.route:
        dosage["route"] = {"text": medication.route}
    if dosage:
        resource["dosage"] = [dosage]

    if medication.start_date:
        resource["effectivePeriod"] = {"start": medication.start_date.isoformat()}
        if medication.end_date:
            resource["effectivePeriod"]["end"] = medication.end_date.isoformat()

    return resource


def vitals_to_fhir(vitals: PatientVitals, patient_id: str) -> list[dict[str, Any]]:
    """Serialize PatientVitals to FHIR R4 Observation resources (one per vital sign)."""
    observations = []
    recorded = vitals.recorded_at.isoformat() if vitals.recorded_at else datetime.utcnow().isoformat()

    vital_mappings = [
        ("heart_rate", vitals.heart_rate, "8867-4", "Heart rate", "/min", "http://unitsofmeasure.org"),
        ("systolic_bp", vitals.systolic_bp, "8480-6", "Systolic blood pressure", "mmHg", "http://unitsofmeasure.org"),
        ("diastolic_bp", vitals.diastolic_bp, "8462-4", "Diastolic blood pressure", "mmHg", "http://unitsofmeasure.org"),
        ("temperature_f", vitals.temperature_f, "8310-5", "Body temperature", "[degF]", "http://unitsofmeasure.org"),
        ("respiratory_rate", vitals.respiratory_rate, "9279-1", "Respiratory rate", "/min", "http://unitsofmeasure.org"),
        ("spo2", vitals.spo2, "2708-6", "Oxygen saturation", "%", "http://unitsofmeasure.org"),
    ]

    for field_name, value, loinc, display, unit, unit_system in vital_mappings:
        if value is not None:
            observations.append({
                "resourceType": "Observation",
                "id": f"{vitals.id}-{field_name}",
                "status": "final",
                "category": [
                    {
                        "coding": [
                            {
                                "system": "http://terminology.hl7.org/CodeSystem/observation-category",
                                "code": "vital-signs",
                            }
                        ]
                    }
                ],
                "code": {
                    "coding": [
                        {"system": "http://loinc.org", "code": loinc, "display": display}
                    ]
                },
                "subject": {"reference": f"Patient/{patient_id}"},
                "effectiveDateTime": recorded,
                "valueQuantity": {
                    "value": value,
                    "unit": unit,
                    "system": unit_system,
                },
            })

    return observations


def patient_to_fhir_bundle(patient: Patient) -> dict[str, Any]:
    """Create a complete FHIR R4 Bundle with patient, conditions, medications, and vitals."""
    entries: list[dict[str, Any]] = []

    # Patient resource
    entries.append({
        "resource": patient_to_fhir(patient),
        "request": {"method": "PUT", "url": f"Patient/{patient.id}"},
    })

    # Conditions
    for condition in patient.conditions:
        entries.append({
            "resource": condition_to_fhir(condition, patient.id),
            "request": {"method": "PUT", "url": f"Condition/{condition.id}"},
        })

    # Medications
    for med in patient.medications:
        entries.append({
            "resource": medication_to_fhir(med, patient.id),
            "request": {"method": "PUT", "url": f"MedicationStatement/{med.id}"},
        })

    # Vitals (latest entry only for bundle)
    if patient.vitals:
        for obs in vitals_to_fhir(patient.vitals[0], patient.id):
            entries.append({
                "resource": obs,
                "request": {"method": "PUT", "url": f"Observation/{obs['id']}"},
            })

    return {
        "resourceType": "Bundle",
        "type": "transaction",
        "entry": entries,
    }


def _map_sex_to_fhir(sex: str | None) -> str:
    """Map sex field to FHIR gender code."""
    if not sex:
        return "unknown"
    mapping = {
        "male": "male",
        "m": "male",
        "female": "female",
        "f": "female",
        "other": "other",
    }
    return mapping.get(sex.lower(), "unknown")
