"""Ending location sharing, always together with its entry in the consent log."""

from datetime import datetime

from app.services.ports import TrackingStore


async def end_sharing(
    tracking: TrackingStore, patient_id: str, appointment_id: str, reason: str, now: datetime
) -> bool:
    """Erases the position. False if the patient was not sharing."""
    ended = await tracking.end(appointment_id)
    if ended:
        await tracking.log_consent(patient_id, appointment_id, reason, now)
    return ended
