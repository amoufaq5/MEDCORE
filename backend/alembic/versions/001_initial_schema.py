"""Initial schema — all tables for MedCore AI.

Revision ID: 001_initial
Revises: None
Create Date: 2026-04-02
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision: str = "001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Extensions
    op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')
    op.execute('CREATE EXTENSION IF NOT EXISTS "pgcrypto"')

    # users
    op.create_table(
        "users",
        sa.Column("id", UUID(as_uuid=False), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("email", sa.String(255), unique=True, nullable=False, index=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("user_type", sa.String(20), nullable=False, server_default="patient"),
        sa.Column("is_active", sa.Boolean, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    # api_keys
    op.create_table(
        "api_keys",
        sa.Column("id", UUID(as_uuid=False), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("user_id", UUID(as_uuid=False), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("key_hash", sa.String(255), nullable=False, unique=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("is_active", sa.Boolean, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
    )

    # patients
    op.create_table(
        "patients",
        sa.Column("id", UUID(as_uuid=False), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("user_id", UUID(as_uuid=False), sa.ForeignKey("users.id"), unique=True, nullable=False),
        sa.Column("first_name", sa.Text, nullable=True),
        sa.Column("last_name", sa.Text, nullable=True),
        sa.Column("date_of_birth", sa.Date, nullable=True),
        sa.Column("sex", sa.String(10), nullable=True),
        sa.Column("weight_kg", sa.Float, nullable=True),
        sa.Column("height_cm", sa.Float, nullable=True),
        sa.Column("blood_type", sa.String(5), nullable=True),
        sa.Column("phone", sa.Text, nullable=True),
        sa.Column("address", sa.Text, nullable=True),
        sa.Column("emergency_contact", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    # patient_conditions
    op.create_table(
        "patient_conditions",
        sa.Column("id", UUID(as_uuid=False), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("patient_id", UUID(as_uuid=False), sa.ForeignKey("patients.id"), nullable=False),
        sa.Column("condition_name", sa.String(255), nullable=False),
        sa.Column("icd10_code", sa.String(10), nullable=True),
        sa.Column("diagnosed_date", sa.Date, nullable=True),
        sa.Column("status", sa.String(20), server_default="active"),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("ix_patient_conditions_patient", "patient_conditions", ["patient_id"])

    # patient_medications
    op.create_table(
        "patient_medications",
        sa.Column("id", UUID(as_uuid=False), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("patient_id", UUID(as_uuid=False), sa.ForeignKey("patients.id"), nullable=False),
        sa.Column("medication_name", sa.String(255), nullable=False),
        sa.Column("generic_name", sa.String(255), nullable=True),
        sa.Column("dosage", sa.String(100), nullable=True),
        sa.Column("frequency", sa.String(100), nullable=True),
        sa.Column("route", sa.String(50), nullable=True),
        sa.Column("ndc_code", sa.String(20), nullable=True),
        sa.Column("start_date", sa.Date, nullable=True),
        sa.Column("end_date", sa.Date, nullable=True),
        sa.Column("is_active", sa.Boolean, server_default="true"),
        sa.Column("prescribed_by", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("ix_patient_medications_patient", "patient_medications", ["patient_id"])

    # patient_allergies
    op.create_table(
        "patient_allergies",
        sa.Column("id", UUID(as_uuid=False), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("patient_id", UUID(as_uuid=False), sa.ForeignKey("patients.id"), nullable=False),
        sa.Column("allergen", sa.String(255), nullable=False),
        sa.Column("reaction", sa.String(255), nullable=True),
        sa.Column("severity", sa.String(20), server_default="moderate"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("ix_patient_allergies_patient", "patient_allergies", ["patient_id"])

    # patient_vitals
    op.create_table(
        "patient_vitals",
        sa.Column("id", UUID(as_uuid=False), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("patient_id", UUID(as_uuid=False), sa.ForeignKey("patients.id"), nullable=False),
        sa.Column("heart_rate", sa.Integer, nullable=True),
        sa.Column("systolic_bp", sa.Integer, nullable=True),
        sa.Column("diastolic_bp", sa.Integer, nullable=True),
        sa.Column("temperature_f", sa.Float, nullable=True),
        sa.Column("respiratory_rate", sa.Integer, nullable=True),
        sa.Column("spo2", sa.Integer, nullable=True),
        sa.Column("weight_kg", sa.Float, nullable=True),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("recorded_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("ix_patient_vitals_patient_date", "patient_vitals", ["patient_id", "recorded_at"])

    # consultation_records
    op.create_table(
        "consultation_records",
        sa.Column("id", UUID(as_uuid=False), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("user_id", UUID(as_uuid=False), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("patient_id", UUID(as_uuid=False), sa.ForeignKey("patients.id"), nullable=True),
        sa.Column("session_id", sa.String(36), nullable=False, index=True),
        sa.Column("query_hash", sa.String(64), nullable=False),
        sa.Column("response_id", sa.String(36), nullable=False),
        sa.Column("domain", sa.String(50), nullable=False),
        sa.Column("confidence", sa.Float, nullable=False),
        sa.Column("confidence_level", sa.String(20), nullable=False),
        sa.Column("escalation_triggered", sa.Boolean, server_default="false"),
        sa.Column("escalation_type", sa.String(50), nullable=True),
        sa.Column("safety_modified", sa.Boolean, server_default="false"),
        sa.Column("processing_time_ms", sa.Integer, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("ix_consultation_user_date", "consultation_records", ["user_id", "created_at"])

    # audit_log
    op.create_table(
        "audit_log",
        sa.Column("id", UUID(as_uuid=False), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("timestamp", sa.DateTime(timezone=True), server_default=sa.text("now()"), index=True),
        sa.Column("user_id", sa.String(36), nullable=True),
        sa.Column("session_id", sa.String(36), nullable=True),
        sa.Column("endpoint", sa.String(255), nullable=False),
        sa.Column("method", sa.String(10), nullable=False),
        sa.Column("user_type", sa.String(20), nullable=True),
        sa.Column("domain", sa.String(50), nullable=True),
        sa.Column("query_hash", sa.String(64), nullable=True),
        sa.Column("response_id", sa.String(36), nullable=True),
        sa.Column("confidence_score", sa.Float, nullable=True),
        sa.Column("escalation_triggered", sa.Boolean, nullable=True),
        sa.Column("safety_modified", sa.Boolean, nullable=True),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("processing_time_ms", sa.Integer, nullable=True),
        sa.Column("status_code", sa.Integer, nullable=True),
    )
    op.create_index("ix_audit_user_time", "audit_log", ["user_id", "timestamp"])


def downgrade() -> None:
    op.drop_table("audit_log")
    op.drop_table("consultation_records")
    op.drop_table("patient_vitals")
    op.drop_table("patient_allergies")
    op.drop_table("patient_medications")
    op.drop_table("patient_conditions")
    op.drop_table("patients")
    op.drop_table("api_keys")
    op.drop_table("users")
