"""The shape of new records, the same whether they come from a dashboard or the command line."""

from datetime import datetime
from uuid import uuid4

from app.core.errors import AppError
from app.domain.appointments import AppointmentStatus
from app.domain.phone import normalize_phone


def new_id(kind: str) -> str:
    return f"{kind}-{uuid4().hex}"


def new_appointment(
    *,
    patient_id: str,
    doctor_id: str,
    hospital_id: str,
    scheduled_at: datetime,
    reason: str,
    origin: tuple[float, float] | None,
    now: datetime,
) -> dict:
    """`origin` is where a simulated journey starts; a real phone's GPS ignores it."""
    return {
        "_id": new_id("appt"),
        "patient_id": patient_id,
        "doctor_id": doctor_id,
        "hospital_id": hospital_id,
        "scheduled_at": scheduled_at.replace(second=0, microsecond=0),
        "reason": reason,
        "status": AppointmentStatus.SCHEDULED.value,
        "demo_origin": {"lat": origin[0], "lng": origin[1]} if origin else None,
        "created_at": now,
    }


def checked_phone(text: str) -> str:
    try:
        return normalize_phone(text)
    except ValueError as error:
        raise AppError(422, "invalid_phone", str(error)) from None
