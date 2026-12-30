from datetime import UTC, datetime, timedelta

import pytest

from app.domain.appointments import AppointmentStatus as S
from app.domain.intelligence import (
    Classification as C,
)
from app.domain.intelligence import (
    PatientSignal,
    QueueEntry,
    Rules,
    advise_queue,
    assess,
)
from app.domain.intelligence import (
    Recommendation as R,
)
from app.domain.queue import QueuePatient, Stage, plan_queue

NOW = datetime(2030, 1, 1, 10, 0, tzinfo=UTC)
RULES = Rules(timedelta(minutes=10), timedelta(minutes=5), timedelta(minutes=10), 150)


def mins(n: float) -> datetime:
    return NOW + timedelta(minutes=n)


def signal(appt: float, eta: float | None, *, live=True, dist=5000.0, status=S.SCHEDULED):
    return PatientSignal(mins(appt), status, live, dist, None if eta is None else mins(eta))


@pytest.mark.parametrize(
    ("appt", "eta", "expected", "recommendation"),
    [
        (30, 20, C.ON_TIME, R.KEEP_ORDER),
        (30, 35, C.ON_TIME, R.KEEP_ORDER),  # exactly at the grace limit
        (30, 36, C.DELAYED, R.KEEP_ORDER),  # late, but little idle time
        (30, 40, C.DELAYED, R.CONSIDER_NEXT),  # exactly at the gap limit
        (30, 10, C.ARRIVING_SOON, R.KEEP_ORDER),  # exactly at the soon limit
        (-20, 5, C.ARRIVING_SOON, R.KEEP_ORDER),  # late, yet nearly here
        (-20, 25, C.DELAYED, R.CONSIDER_NEXT),
        (30, -1, C.ARRIVING_SOON, R.KEEP_ORDER),  # ETA has just elapsed
    ],
)
def test_moving_patient(appt, eta, expected, recommendation):
    result = assess(signal(appt, eta), NOW, RULES)
    assert (result.classification, result.recommendation) == (expected, recommendation)


def test_minutes_late():
    assert assess(signal(-20, 5), NOW, RULES).minutes_late == 25
    assert assess(signal(30, 20), NOW, RULES).minutes_late == 0


def test_arrival_radius():
    assert assess(signal(5, 1, dist=150), NOW, RULES).classification == C.ARRIVED
    assert assess(signal(5, 1, dist=151), NOW, RULES).classification == C.ARRIVING_SOON
    assert assess(signal(5, 1, dist=10, live=False), NOW, RULES).classification == C.UNKNOWN


@pytest.mark.parametrize("bad", [signal(30, 20, live=False), signal(30, None)])
def test_no_trustworthy_data_is_unknown(bad):
    result = assess(bad, NOW, RULES)
    assert (result.classification, result.recommendation) == (C.UNKNOWN, R.MONITOR)


def test_overdue_without_data_suggests_next():
    result = assess(signal(-6, None, live=False), NOW, RULES)
    assert (result.classification, result.recommendation) == (C.UNKNOWN, R.CONSIDER_NEXT)


def entry(name, sig):
    return QueueEntry(name, name, sig.scheduled_at, sig.status, assess(sig, NOW, RULES))


def advise(*entries):
    """In the planned order, as the dashboard passes them."""
    stages = {S.IN_PROGRESS: Stage.IN_PROGRESS, S.COMPLETED: Stage.COMPLETED}
    patients = [
        QueuePatient(
            e.appointment_id,
            e.scheduled_at,
            stages.get(e.status, Stage.WAITING),
            e.assessment.classification == C.ARRIVED,
            None if e.assessment.classification == C.ARRIVED else e.assessment.expected_at,
        )
        for e in entries
    ]
    order = list(plan_queue(patients, NOW, timedelta(minutes=15), RULES.delay_grace))
    return advise_queue(sorted(entries, key=lambda e: order.index(e.appointment_id)), NOW, RULES)


LATE = entry("Late", signal(5, 40))


def test_queue_suggests_near_or_present_patient():
    near = entry("Near", signal(20, 8))
    present = entry("Here", signal(30, None, live=False, status=S.CHECKED_IN))
    assert (advise(near, LATE).action, advise(near, LATE).appointment_id) == ("see_next", "Near")
    assert advise(LATE, present).appointment_id == "Here"


def test_queue_does_not_suggest_unknown_or_distant_patients():
    unknown, far = entry("U", signal(20, None, live=False)), entry("F", signal(30, 25))
    advice = advise(LATE, unknown, far)
    assert (advice.action, advice.appointment_id) == ("wait", "U")
    assert "not here yet" in advice.message


def test_queue_skips_alternative_with_too_little_gain():
    head, other = entry("A", signal(-5, 15)), entry("B", signal(20, 11))
    assert advise(head, other).action == "no_alternative"


def test_queue_other_states():
    assert advise().action == "queue_empty"
    assert advise(entry("A", signal(10, 12))).action == "wait"
    assert advise(entry("A", signal(0, None, status=S.CHECKED_IN))).action == "see_now"
    busy = entry("B", signal(-10, None, status=S.IN_PROGRESS))
    assert advise(LATE, busy).action == "in_consultation"
