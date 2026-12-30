"""Queue numbers: the actual one by appointment, the new one by arrival.

Pure rules, no I/O and no clock. The plan is advisory and is worked out on every read.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum

# A longer pause between appointments starts a new session, such as morning and evening OPD.
# Unlike a calendar day, this needs no time zone and does not break at midnight.
SESSION_GAP = timedelta(hours=4)
_LONG_AGO = datetime.min.replace(tzinfo=UTC)


class Stage(StrEnum):
    WAITING = "waiting"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    ABSENT = "absent"


@dataclass(frozen=True)
class QueuePatient:
    id: str
    scheduled_at: datetime
    stage: Stage = Stage.WAITING
    present: bool = False
    arrival: datetime | None = None  # when they came or are expected; None if unknown
    started_at: datetime | None = None
    booked_at: datetime | None = None  # decides between equal appointment times


@dataclass(frozen=True)
class Place:
    number: int
    new_number: int | None = None  # only while waiting
    ahead: int | None = None  # waiting patients before this one
    expected_start: datetime | None = None


def late_by(patient: QueuePatient, now: datetime) -> timedelta:
    """Negative when early. Without any news, the time that has passed counts."""
    if patient.arrival is not None:
        return patient.arrival - patient.scheduled_at
    if patient.present or patient.stage != Stage.WAITING:
        return timedelta()  # nobody recorded when they came
    return now - patient.scheduled_at


def plan_queue(
    patients: Sequence[QueuePatient], now: datetime, consultation: timedelta, grace: timedelta
) -> dict[str, Place]:
    """Places for all of one doctor's patients. Waiting ones come out in the order to be seen."""
    sessions = _sessions(patients)
    number: dict[str, int] = {}
    opens: dict[str, datetime] = {}  # the earliest time the doctor sees anyone from that session
    for session in sessions:
        begun = any(p.stage in (Stage.IN_PROGRESS, Stage.COMPLETED) for p in session)
        for i, p in enumerate(session, start=1):
            number[p.id] = i
            opens[p.id] = now if begun else max(now, session[0].scheduled_at)

    free = now
    for p in patients:
        if p.stage == Stage.IN_PROGRESS:
            # Once a consultation overruns, assume that it is about to end.
            free = max(free, (p.started_at or now) + consultation)

    waiting = [p for p in patients if p.stage == Stage.WAITING]
    silent = {
        p.id for p in waiting if not p.present and p.arrival is None and late_by(p, now) > grace
    }
    order = _order(
        [p for p in waiting if p.id not in silent], opens, now, free, consultation, grace
    )
    order += [(p, None) for p in sorted(waiting, key=_by_appointment) if p.id in silent]

    # Each session shares out the numbers its waiting patients hold.
    free_numbers = {
        p.id: iter([number[q.id] for q in session if q.stage == Stage.WAITING])
        for session in sessions
        for p in session[:1]
    }
    session_of = {p.id: session[0].id for session in sessions for p in session}
    places = {
        p.id: Place(
            number[p.id],
            next(free_numbers[session_of[p.id]]),
            ahead if start is not None else None,
            start,
        )
        for ahead, (p, start) in enumerate(order)
    }
    for p in patients:
        if p.stage != Stage.WAITING:
            places[p.id] = Place(number[p.id])
    return places


def _by_appointment(patient: QueuePatient) -> tuple:
    return patient.scheduled_at, patient.booked_at or _LONG_AGO, patient.id


def _sessions(patients: Sequence[QueuePatient]) -> list[list[QueuePatient]]:
    sessions: list[list[QueuePatient]] = []
    for patient in sorted(patients, key=_by_appointment):
        if sessions and patient.scheduled_at - sessions[-1][-1].scheduled_at <= SESSION_GAP:
            sessions[-1].append(patient)
        else:
            sessions.append([patient])
    return sessions


def _order(
    expected: list[QueuePatient],
    opens: dict[str, datetime],
    now: datetime,
    free: datetime,
    consultation: timedelta,
    grace: timedelta,
) -> list[tuple[QueuePatient, datetime | None]]:
    """Whoever is on time keeps their appointment's place; whoever is late gets the place of
    their arrival. Someone further back goes first only in a gap that delays nobody."""

    def place(p: QueuePatient) -> tuple:
        late = late_by(p, now) > grace
        return (p.scheduled_at + late_by(p, now) if late else p.scheduled_at, *_by_appointment(p))

    def ready(p: QueuePatient) -> datetime:
        return max(opens[p.id], opens[p.id] if p.present else p.arrival or p.scheduled_at)

    left = sorted(expected, key=place)
    order: list[tuple[QueuePatient, datetime | None]] = []
    while left:
        due = max(free, ready(left[0]))
        chosen = next((p for p in left if max(free, ready(p)) + consultation <= due), left[0])
        start = max(free, ready(chosen))
        order.append((chosen, start))
        left.remove(chosen)
        free = start + consultation
    return order
