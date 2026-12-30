"""Turns stored appointments into the queue numbers shown on the dashboards."""

from dataclasses import asdict
from datetime import datetime, timedelta

from app.core.config import Settings
from app.domain.appointments import AppointmentStatus
from app.domain.intelligence import Assessment, Classification
from app.domain.queue import QueuePatient, Stage, late_by, plan_queue

_STAGE = {
    AppointmentStatus.SCHEDULED: Stage.WAITING,
    AppointmentStatus.CHECKED_IN: Stage.WAITING,
    AppointmentStatus.IN_PROGRESS: Stage.IN_PROGRESS,
    AppointmentStatus.COMPLETED: Stage.COMPLETED,
    AppointmentStatus.NO_SHOW: Stage.ABSENT,
}


def queue_views(
    appointments: list[dict],
    sessions: dict[str, dict],
    assessments: dict[str, Assessment],
    now: datetime,
    settings: Settings,
) -> dict[str, dict]:
    """By appointment id, planned per doctor, waiting patients in the order to be seen.

    `assessments` covers the open visits on the screen. An older visit that nobody closed
    keeps its number but no longer waits.
    """
    grace = timedelta(minutes=settings.delay_grace_minutes)
    consultation = timedelta(minutes=settings.consultation_minutes)
    by_doctor: dict[str, dict[str, QueuePatient]] = {}
    for appointment in appointments:
        appointment_id = appointment["_id"]
        by_doctor.setdefault(appointment["doctor_id"], {})[appointment_id] = _queue_patient(
            appointment, sessions.get(appointment_id), assessments.get(appointment_id), now, grace
        )

    views = {}
    for patients in by_doctor.values():
        places = plan_queue(list(patients.values()), now, consultation, grace)
        for appointment_id, place in places.items():
            patient = patients[appointment_id]
            late = late_by(patient, now)
            views[appointment_id] = asdict(place) | {
                "arrived_at": patient.arrival if patient.present else None,
                "minutes_late": max(0, round(late.total_seconds() / 60)),
                "is_late": late > grace,
            }
    return views


def _queue_patient(
    appointment: dict,
    session: dict | None,
    assessment: Assessment | None,
    now: datetime,
    grace: timedelta,
) -> QueuePatient:
    stage = _STAGE[AppointmentStatus(appointment["status"])]
    if assessment is None and stage in (Stage.WAITING, Stage.IN_PROGRESS):
        stage = Stage.ABSENT

    if stage == Stage.WAITING:
        present, arrival = _arrival(appointment, session, assessment, now, grace)
    elif stage == Stage.ABSENT:
        present, arrival = False, None
    else:
        present, arrival = True, appointment.get("arrived_at")
    return QueuePatient(
        id=appointment["_id"],
        scheduled_at=appointment["scheduled_at"],
        stage=stage,
        present=present,
        arrival=arrival,
        started_at=appointment.get("started_at"),
        booked_at=appointment.get("created_at"),
    )


def _arrival(
    appointment: dict,
    session: dict | None,
    assessment: Assessment,
    now: datetime,
    grace: timedelta,
) -> tuple[bool, datetime | None]:
    """Whether a waiting patient is here, and when they came or are expected."""
    reached_at = session.get("reached_at") if session else None
    # Reaching the hospital counts even if the phone goes quiet there.
    if assessment.classification == Classification.ARRIVED or reached_at:
        return True, appointment.get("arrived_at") or reached_at
    return False, assessment.expected_at or _last_estimate(session, now, grace)


def _last_estimate(session: dict | None, now: datetime, grace: timedelta) -> datetime | None:
    """When the signal drops, the last estimate still counts until it has clearly passed."""
    if not session or not session["route"]:
        return None
    route = session["route"]
    arrival = route["computed_at"] + timedelta(seconds=route["duration_s"])
    return max(arrival, now) if now - arrival <= grace else None
