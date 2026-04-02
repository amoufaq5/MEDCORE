"""Session and consultation record repository."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.data.models.patient import ConsultationRecord


async def create_consultation_record(db: AsyncSession, data: dict[str, Any]) -> ConsultationRecord:
    """Create a new consultation record."""
    record = ConsultationRecord(**data)
    db.add(record)
    await db.flush()
    return record


async def get_consultation_history(
    db: AsyncSession, user_id: str, patient_id: str | None = None, limit: int = 50
) -> list[ConsultationRecord]:
    """Get consultation history for a user, optionally filtered by patient."""
    stmt = select(ConsultationRecord).where(ConsultationRecord.user_id == user_id)
    if patient_id:
        stmt = stmt.where(ConsultationRecord.patient_id == patient_id)
    stmt = stmt.order_by(ConsultationRecord.created_at.desc()).limit(limit)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_consultation_by_id(db: AsyncSession, record_id: str) -> ConsultationRecord | None:
    """Get a single consultation record."""
    result = await db.execute(select(ConsultationRecord).where(ConsultationRecord.id == record_id))
    return result.scalar_one_or_none()
