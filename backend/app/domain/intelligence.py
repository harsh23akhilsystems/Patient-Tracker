"""Appointment intelligence: deterministic rules, no I/O and no clock access.

Everything is a pure function of its inputs, so each rule can be tested and
explained. Output is advisory only; the doctor always decides.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from app.domain.appointments import AppointmentStatus


class Classification(StrEnum):
    ON_TIME = "on_time"
    ARRIVING_SOON = "arriving_soon"
    DELAYED = "delayed"
    ARRIVED = "arrived"
    UNKNOWN = "unknown"  # no trustworthy live data: never guess


class Recommendation(StrEnum):
    READY = "ready"
    KEEP_ORDER = "keep_order"
    CONSIDER_NEXT = "consider_next"
    MONITOR = "monitor"


@dataclass(frozen=True)
class Rules:
    arriving_soon: timedelta
    delay_grace: timedelta
    consider_next_gap: timedelta
    arrival_radius_m: float


@dataclass(frozen=True)
class PatientSignal:
    """What is known about one patient right now."""

    scheduled_at: datetime
    status: AppointmentStatus
    location_is_live: bool = False
    distance_to_hospital_m: float | None = None  # straight line, for arrival detection
    arrival_at: datetime | None = None  # from the road route


@dataclass(frozen=True)
class Assessment:
    classification: Classification
    recommendation: Recommendation
    reason: str
    minutes_late: int  # expected arrival vs. appointment time; 0 when not late/unknown
    expected_at: datetime | None  # when the patient should be available


@dataclass(frozen=True)
class QueueEntry:
    appointment_id: str
    patient_name: str
    scheduled_at: datetime
    status: AppointmentStatus
    assessment: Assessment


@dataclass(frozen=True)
class QueueAdvice:
    action: str  # in_consultation | see_now | wait | see_next | no_alternative | queue_empty
    message: str
    appointment_id: str | None = None


def _minutes(delta: timedelta) -> int:
    return max(0, round(delta.total_seconds() / 60))


def assess(signal: PatientSignal, now: datetime, rules: Rules) -> Assessment:
    present = signal.status in (AppointmentStatus.CHECKED_IN, AppointmentStatus.IN_PROGRESS)
    if present:
        return Assessment(
            Classification.ARRIVED, Recommendation.READY, "Patient is checked in.", 0, now
        )

    if (
        signal.location_is_live
        and signal.distance_to_hospital_m is not None
        and signal.distance_to_hospital_m <= rules.arrival_radius_m
    ):
        return Assessment(
            Classification.ARRIVED,
            Recommendation.READY,
            "Live location is at the hospital. Confirm check-in.",
            0,
            now,
        )

    if not signal.location_is_live or signal.arrival_at is None:
        overdue = now - signal.scheduled_at
        if overdue > rules.delay_grace:
            return Assessment(
                Classification.UNKNOWN,
                Recommendation.CONSIDER_NEXT,
                f"{_minutes(overdue)} min past the appointment with no live arrival estimate.",
                0,
                None,
            )
        return Assessment(
            Classification.UNKNOWN,
            Recommendation.MONITOR,
            "No live arrival estimate available.",
            0,
            None,
        )

    arrival = max(signal.arrival_at, now)
    late_by = arrival - signal.scheduled_at
    minutes_late = _minutes(late_by)

    if arrival - now <= rules.arriving_soon:
        classification = Classification.ARRIVING_SOON
    elif late_by > rules.delay_grace:
        classification = Classification.DELAYED
    else:
        classification = Classification.ON_TIME

    # Time the doctor would sit idle if they held this slot for the patient.
    idle = arrival - max(now, signal.scheduled_at)
    if idle >= rules.consider_next_gap:
        recommendation = Recommendation.CONSIDER_NEXT
        reason = f"Holding this slot would leave about {_minutes(idle)} min idle."
    else:
        recommendation = Recommendation.KEEP_ORDER
        reason = (
            f"Expected about {minutes_late} min after the appointment time."
            if minutes_late
            else "Expected by the appointment time."
        )
    return Assessment(classification, recommendation, reason, minutes_late, arrival)


def advise_queue(entries: Sequence[QueueEntry], now: datetime, rules: Rules) -> QueueAdvice:
    """Suggest who the doctor should see next. `entries` are in the planned order (queue.py)."""
    current = next((e for e in entries if e.status == AppointmentStatus.IN_PROGRESS), None)
    if current:
        return QueueAdvice(
            "in_consultation",
            f"{current.patient_name} is in consultation.",
            current.appointment_id,
        )

    open_statuses = (AppointmentStatus.SCHEDULED, AppointmentStatus.CHECKED_IN)
    waiting = [e for e in entries if e.status in open_statuses]
    if not waiting:
        return QueueAdvice("queue_empty", "No patients are waiting in the queue.")

    first = waiting[0]
    head = min(waiting, key=lambda e: e.scheduled_at)
    here = first.assessment.recommendation == Recommendation.READY
    if first.scheduled_at == head.scheduled_at:
        if here:
            return QueueAdvice(
                "see_now", f"{first.patient_name} is here and next in line.", first.appointment_id
            )
        if first.assessment.recommendation != Recommendation.CONSIDER_NEXT:
            return QueueAdvice(
                "wait",
                f"Keep the current order. {first.patient_name} is next. {first.assessment.reason}",
                first.appointment_id,
            )
        return QueueAdvice(
            "no_alternative",
            f"{first.patient_name} may hold up the queue, but no later patient is close enough "
            f"to go first. {first.assessment.reason}",
            first.appointment_id,
        )
    available = first.assessment.expected_at
    if available is not None and available - now <= rules.arriving_soon:
        when = "is already here" if here else f"is about {_minutes(available - now)} min away"
        return QueueAdvice(
            "see_next",
            f"Consider seeing {first.patient_name} before {head.patient_name}: "
            f"{first.patient_name} {when}. {head.assessment.reason}",
            first.appointment_id,
        )
    return QueueAdvice(
        "wait",
        f"{first.patient_name} is next, but is not here yet. {first.assessment.reason}",
        first.appointment_id,
    )
