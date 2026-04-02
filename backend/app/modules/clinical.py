"""Symptom to differential diagnosis engine."""

from typing import Any


def build_clinical_context(
    symptoms: list[str],
    patient_demographics: dict[str, Any] | None = None,
    medical_history: list[str] | None = None,
) -> str:
    """Build a clinical context string for the inference engine.

    This prepares structured symptom and history data into a format
    the model can reason over effectively.
    """
    parts = ["Clinical Assessment Context:"]

    if patient_demographics:
        age = patient_demographics.get("age")
        sex = patient_demographics.get("sex")
        if age and sex:
            parts.append(f"Patient: {age}-year-old {sex}")
        elif age:
            parts.append(f"Patient age: {age}")

    if symptoms:
        parts.append(f"Presenting symptoms: {', '.join(symptoms)}")

    if medical_history:
        parts.append(f"Relevant medical history: {', '.join(medical_history)}")

    return "\n".join(parts)


def extract_symptoms_from_query(query: str) -> list[str]:
    """Extract symptom mentions from a free-text query using keyword matching.

    This is a simple rule-based extractor. A production system would use NER.
    """
    symptom_keywords = [
        "headache", "fever", "cough", "pain", "nausea", "vomiting", "diarrhea",
        "fatigue", "dizziness", "shortness of breath", "chest pain", "sore throat",
        "runny nose", "congestion", "rash", "swelling", "bleeding", "numbness",
        "tingling", "weakness", "confusion", "blurred vision", "weight loss",
        "weight gain", "insomnia", "anxiety", "depression", "palpitations",
        "joint pain", "muscle pain", "back pain", "abdominal pain", "cramping",
    ]

    query_lower = query.lower()
    found = [s for s in symptom_keywords if s in query_lower]
    return found


def calculate_symptom_severity(symptoms: list[str], vitals: dict[str, Any] | None = None) -> str:
    """Estimate symptom severity based on symptom combination and vitals.

    Returns: 'mild', 'moderate', 'severe', or 'critical'
    """
    critical_symptoms = {"chest pain", "shortness of breath", "confusion", "bleeding"}
    severe_symptoms = {"fever", "vomiting", "weakness", "numbness"}

    has_critical = any(s in critical_symptoms for s in symptoms)
    has_severe = any(s in severe_symptoms for s in symptoms)

    if vitals:
        hr = vitals.get("heart_rate")
        spo2 = vitals.get("spo2")
        temp = vitals.get("temperature_f")

        if spo2 and spo2 < 90:
            return "critical"
        if hr and (hr > 150 or hr < 40):
            return "critical"
        if temp and temp > 104:
            return "severe"

    if has_critical:
        return "severe"
    if has_severe or len(symptoms) >= 4:
        return "moderate"
    return "mild"
