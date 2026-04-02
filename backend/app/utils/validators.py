"""Medical data validators."""

import re
from datetime import date


def validate_icd10_code(code: str) -> bool:
    """Validate ICD-10 code format (e.g., A00.0, E11.9, Z87.891)."""
    pattern = r"^[A-Z][0-9]{2}(\.[0-9]{1,4})?$"
    return bool(re.match(pattern, code.upper()))


def validate_ndc_code(code: str) -> bool:
    """Validate National Drug Code format (4-4-2, 5-3-2, or 5-4-1)."""
    pattern = r"^(\d{4}-\d{4}-\d{2}|\d{5}-\d{3}-\d{2}|\d{5}-\d{4}-\d{1})$"
    return bool(re.match(pattern, code))


def validate_date_of_birth(dob: date) -> bool:
    """Validate DOB is reasonable (not in future, not older than 150 years)."""
    today = date.today()
    if dob > today:
        return False
    age = (today - dob).days / 365.25
    return 0 <= age <= 150


def validate_vitals(
    heart_rate: int | None = None,
    systolic_bp: int | None = None,
    diastolic_bp: int | None = None,
    temperature_f: float | None = None,
    respiratory_rate: int | None = None,
    spo2: int | None = None,
) -> list[str]:
    """Validate vital signs are within physiologically possible ranges. Returns list of errors."""
    errors = []
    if heart_rate is not None and not (20 <= heart_rate <= 300):
        errors.append(f"Heart rate {heart_rate} outside possible range (20-300)")
    if systolic_bp is not None and not (40 <= systolic_bp <= 300):
        errors.append(f"Systolic BP {systolic_bp} outside possible range (40-300)")
    if diastolic_bp is not None and not (20 <= diastolic_bp <= 200):
        errors.append(f"Diastolic BP {diastolic_bp} outside possible range (20-200)")
    if temperature_f is not None and not (85.0 <= temperature_f <= 113.0):
        errors.append(f"Temperature {temperature_f}°F outside possible range (85-113)")
    if respiratory_rate is not None and not (4 <= respiratory_rate <= 60):
        errors.append(f"Respiratory rate {respiratory_rate} outside possible range (4-60)")
    if spo2 is not None and not (0 <= spo2 <= 100):
        errors.append(f"SpO2 {spo2} outside possible range (0-100)")
    return errors


def validate_email(email: str) -> bool:
    """Basic email validation."""
    pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
    return bool(re.match(pattern, email))


def validate_password_strength(password: str) -> list[str]:
    """Validate password meets security requirements. Returns list of failures."""
    errors = []
    if len(password) < 8:
        errors.append("Password must be at least 8 characters")
    if not re.search(r"[A-Z]", password):
        errors.append("Password must contain an uppercase letter")
    if not re.search(r"[a-z]", password):
        errors.append("Password must contain a lowercase letter")
    if not re.search(r"[0-9]", password):
        errors.append("Password must contain a digit")
    if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", password):
        errors.append("Password must contain a special character")
    return errors
