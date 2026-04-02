"""Tests for patient CRUD, PHI encryption, and FHIR export."""

import base64
import os

import pytest


class TestPHIEncryption:
    """Test PHI encryption utilities."""

    def setup_method(self):
        # Generate a test key (32 bytes, base64 encoded)
        self.test_key = base64.b64encode(os.urandom(32)).decode("utf-8")

    def test_encrypt_decrypt_roundtrip(self):
        from backend.app.utils.crypto import decrypt_phi, encrypt_phi
        plaintext = "John Doe"
        encrypted = encrypt_phi(plaintext, self.test_key)
        assert encrypted != plaintext, "Encrypted value must differ from input"
        decrypted = decrypt_phi(encrypted, self.test_key)
        assert decrypted == plaintext

    def test_encrypt_empty_string(self):
        from backend.app.utils.crypto import decrypt_phi, encrypt_phi
        assert encrypt_phi("", self.test_key) == ""
        assert decrypt_phi("", self.test_key) == ""

    def test_different_encryptions_differ(self):
        from backend.app.utils.crypto import encrypt_phi
        e1 = encrypt_phi("test", self.test_key)
        e2 = encrypt_phi("test", self.test_key)
        # GCM uses random nonce, so same plaintext produces different ciphertext
        assert e1 != e2

    def test_wrong_key_fails(self):
        from backend.app.utils.crypto import decrypt_phi, encrypt_phi
        wrong_key = base64.b64encode(os.urandom(32)).decode("utf-8")
        encrypted = encrypt_phi("secret", self.test_key)
        with pytest.raises(Exception):
            decrypt_phi(encrypted, wrong_key)

    def test_invalid_key_length(self):
        from backend.app.utils.crypto import encrypt_phi
        short_key = base64.b64encode(b"short").decode("utf-8")
        with pytest.raises(ValueError):
            encrypt_phi("test", short_key)


class TestFHIRExport:
    """Test FHIR R4 serialization."""

    def test_patient_to_fhir_has_resource_type(self):
        from unittest.mock import MagicMock
        from backend.app.data.fhir import patient_to_fhir

        patient = MagicMock()
        patient.id = "test-123"
        patient.first_name = "Jane"
        patient.last_name = "Doe"
        patient.date_of_birth = None
        patient.sex = "female"
        patient.phone = None
        patient.address = None
        patient.updated_at = None

        result = patient_to_fhir(patient)
        assert result["resourceType"] == "Patient"
        assert result["id"] == "test-123"
        assert result["gender"] == "female"

    def test_patient_fhir_bundle_structure(self):
        from unittest.mock import MagicMock
        from backend.app.data.fhir import patient_to_fhir_bundle

        patient = MagicMock()
        patient.id = "test-456"
        patient.first_name = "John"
        patient.last_name = "Smith"
        patient.date_of_birth = None
        patient.sex = "male"
        patient.phone = None
        patient.address = None
        patient.updated_at = None
        patient.conditions = []
        patient.medications = []
        patient.vitals = []

        bundle = patient_to_fhir_bundle(patient)
        assert bundle["resourceType"] == "Bundle"
        assert bundle["type"] == "transaction"
        assert len(bundle["entry"]) >= 1
        assert bundle["entry"][0]["resource"]["resourceType"] == "Patient"

    def test_condition_fhir_has_icd10(self):
        from unittest.mock import MagicMock
        from backend.app.data.fhir import condition_to_fhir

        condition = MagicMock()
        condition.id = "cond-1"
        condition.condition_name = "Type 2 Diabetes"
        condition.icd10_code = "E11.9"
        condition.status = "active"
        condition.diagnosed_date = None

        result = condition_to_fhir(condition, "patient-1")
        assert result["resourceType"] == "Condition"
        assert result["code"]["coding"][0]["code"] == "E11.9"
        assert result["code"]["coding"][0]["system"] == "http://hl7.org/fhir/sid/icd-10-cm"


class TestValidators:
    """Test medical data validators."""

    def test_valid_icd10_codes(self):
        from backend.app.utils.validators import validate_icd10_code
        assert validate_icd10_code("E11.9")
        assert validate_icd10_code("A00.0")
        assert validate_icd10_code("Z87")

    def test_invalid_icd10_codes(self):
        from backend.app.utils.validators import validate_icd10_code
        assert not validate_icd10_code("123")
        assert not validate_icd10_code("")
        assert not validate_icd10_code("ABCD")

    def test_password_strength(self):
        from backend.app.utils.validators import validate_password_strength
        assert len(validate_password_strength("Test1234!")) == 0
        assert len(validate_password_strength("weak")) > 0
        assert len(validate_password_strength("nouppercase1!")) > 0

    def test_email_validation(self):
        from backend.app.utils.validators import validate_email
        assert validate_email("user@example.com")
        assert validate_email("test.name@domain.org")
        assert not validate_email("invalid")
        assert not validate_email("@domain.com")

    def test_vitals_validation(self):
        from backend.app.utils.validators import validate_vitals
        assert len(validate_vitals(heart_rate=72, spo2=98)) == 0
        assert len(validate_vitals(heart_rate=500)) > 0
        assert len(validate_vitals(spo2=150)) > 0
