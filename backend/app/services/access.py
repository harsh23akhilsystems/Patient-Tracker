"""Which appointments a doctor or a member of staff may reach."""

from app.core.errors import not_found
from app.repositories.repositories import AppointmentRepository


def viewer_scope(viewer: dict) -> tuple[str, str]:
    """Doctors reach their own appointments, staff everyone's at their hospital."""
    if viewer["role"] == "staff":
        return "hospital_id", viewer["hospital_id"]
    return "doctor_id", viewer["_id"]


async def reachable_appointment(
    appointments: AppointmentRepository, viewer: dict, appointment_id: str
) -> dict:
    found = await appointments.one_for_owner(*viewer_scope(viewer), appointment_id)
    if not found:
        raise not_found("Appointment")
    return found
