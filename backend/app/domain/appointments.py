from datetime import datetime
from enum import StrEnum


class AppointmentStatus(StrEnum):
    SCHEDULED = "scheduled"
    CHECKED_IN = "checked_in"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    NO_SHOW = "no_show"


_S = AppointmentStatus
ALLOWED_TRANSITIONS: dict[AppointmentStatus, set[AppointmentStatus]] = {
    _S.SCHEDULED: {_S.CHECKED_IN, _S.IN_PROGRESS, _S.COMPLETED, _S.NO_SHOW},
    _S.CHECKED_IN: {_S.IN_PROGRESS, _S.COMPLETED, _S.NO_SHOW, _S.SCHEDULED},
    _S.IN_PROGRESS: {_S.COMPLETED, _S.CHECKED_IN},
    _S.COMPLETED: set(),  # undone by reopening, which restores the earlier status
    _S.NO_SHOW: {_S.SCHEDULED, _S.CHECKED_IN},
}

# Front-desk staff manage arrivals and record finished OPD visits; only doctors start one.
STAFF_STATUSES = {_S.CHECKED_IN, _S.COMPLETED, _S.NO_SHOW, _S.SCHEDULED}


def in_hospital(status: AppointmentStatus, distance_m: float | None, radius_m: float) -> bool:
    """Checked in at the desk, or the last known position is within the radius."""
    if status in (_S.CHECKED_IN, _S.IN_PROGRESS):
        return True
    return status == _S.SCHEDULED and distance_m is not None and distance_m <= radius_m


def transitions_for(role: str, current: AppointmentStatus) -> set[AppointmentStatus]:
    allowed = ALLOWED_TRANSITIONS[current]
    if role == "doctor":
        return allowed
    # Staff can finish a consultation the doctor has started, but not undo it.
    return allowed & ({_S.COMPLETED} if current == _S.IN_PROGRESS else STAFF_STATUSES)


def recorded_times(
    current: AppointmentStatus, new: AppointmentStatus, now: datetime, arrived_at: datetime | None
) -> dict:
    """The fields that change together with the status. `arrived_at` is when the patient is
    known to have come, if that was before `now`."""
    times: dict = {}
    if new == _S.COMPLETED:
        times = {"completed_at": now, "completed_from": current}
    elif new == _S.SCHEDULED:
        times = {"arrived_at": None, "started_at": None}
    elif new == _S.IN_PROGRESS:
        times = {"started_at": now}
    elif new == _S.CHECKED_IN:
        times = {"started_at": None}
    # Coming back from a consultation is not a second arrival.
    if current in (_S.SCHEDULED, _S.NO_SHOW) and new in (_S.CHECKED_IN, _S.IN_PROGRESS):
        times["arrived_at"] = arrived_at or now
    return times
