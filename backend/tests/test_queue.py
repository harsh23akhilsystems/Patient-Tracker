import random
from datetime import UTC, datetime, timedelta
from itertools import pairwise

import pytest

from app.demo_data import seed_demo_data
from app.domain.queue import QueuePatient, Stage, late_by, plan_queue
from scripts.manage import add_user
from tests.conftest import PASSWORD

NOW = datetime(2030, 1, 1, 10, 20, tzinfo=UTC)
CONSULTATION, GRACE = timedelta(minutes=15), timedelta(minutes=5)


def mins(n: float | None) -> datetime | None:
    return None if n is None else NOW + timedelta(minutes=n)


def coming(name: str, appt: float, arrival: float | None = None) -> QueuePatient:
    return QueuePatient(name, mins(appt), arrival=mins(arrival))


def here(name: str, appt: float, arrived: float | None = None) -> QueuePatient:
    return QueuePatient(name, mins(appt), present=True, arrival=mins(arrived))


def closed(name: str, appt: float, stage=Stage.COMPLETED, started=None) -> QueuePatient:
    return QueuePatient(name, mins(appt), stage, started_at=mins(started))


def plan(*patients):
    return plan_queue(patients, NOW, CONSULTATION, GRACE)


def numbers(places):
    return {k: (p.number, p.new_number) for k, p in places.items()}


def order(places):
    return [k for k, p in places.items() if p.new_number]


def test_nothing_changes_when_everyone_is_on_time():
    places = plan(coming("a", 10, 8), coming("b", 25), coming("c", 40, 38))
    assert numbers(places) == {"a": (1, 1), "b": (2, 2), "c": (3, 3)}
    assert [p.expected_start for p in places.values()] == [mins(10), mins(25), mins(40)]
    assert [p.ahead for p in places.values()] == [0, 1, 2]


@pytest.mark.parametrize(("arrives", "new"), [(15, 1), (24, 1), (26, 2), (41, 3), (90, 4)])
def test_the_later_the_arrival_the_later_the_number(arrives, new):
    places = plan(coming("a", 10, arrives), coming("b", 25), coming("c", 40), coming("d", 55))
    assert places["a"].new_number == new


def test_present_patients_go_by_arrival():
    places = plan(here("late", -30, -3), here("early", -5, -12), here("later", 0, -1))
    assert order(places) == ["early", "late", "later"]
    assert numbers(places)["late"] == (1, 2)


def test_early_patient_fills_only_a_gap_that_delays_nobody():
    done = closed("done", -20)
    assert order(plan(done, coming("b", 12), here("c", 40, 0))) == ["b", "c"]
    assert order(plan(done, coming("b", 15), here("c", 40, 0))) == ["c", "b"]


def test_always_four_minutes_away_does_not_hold_the_queue():
    assert order(plan(coming("a", -50, 4), here("b", -35, -40))) == ["b", "a"]


def test_overdue_without_news_goes_last_without_a_time():
    places = plan(coming("a", -20), coming("b", 10))
    assert numbers(places) == {"b": (2, 1), "a": (1, 2)}
    assert (places["a"].expected_start, places["a"].ahead) == (None, None)


def test_closed_visits_keep_their_numbers():
    places = plan(closed("done", -40), closed("absent", -25, Stage.ABSENT), coming("a", 5))
    assert numbers(places) == {"done": (1, None), "absent": (2, None), "a": (3, 3)}


@pytest.mark.parametrize(("started", "free"), [(-6, 9), (-40, 0), (None, 15)])
def test_next_turn_follows_the_current_consultation(started, free):
    places = plan(closed("now", -10, Stage.IN_PROGRESS, started), here("a", -5, -5))
    assert (places["a"].expected_start, places["a"].ahead) == (mins(free), 0)


def test_doctor_does_not_wait_for_the_first_appointment_once_begun():
    assert plan(closed("x", 5), here("a", 30, 0))["a"].expected_start == NOW
    assert plan(coming("x", 5), here("a", 30, 0))["a"].expected_start == mins(20)


def test_sessions_have_their_own_numbers_but_share_the_doctor():
    places = plan(coming("a", 0), coming("b", 240), coming("c", 481))
    assert [p.number for p in places.values()] == [1, 2, 1]
    # A forgotten morning patient neither blocks the evening nor takes its numbers.
    places = plan(coming("old", -300), here("x", 0, -2), here("y", 10, -2))
    assert order(places) == ["x", "y", "old"]
    assert numbers(places) == {"x": (1, 1), "y": (2, 2), "old": (1, 1)}
    busy = plan(closed("now", 300, Stage.IN_PROGRESS, -1), here("a", -10, -10))
    assert busy["a"].expected_start == mins(14)


def test_equal_times_are_numbered_by_booking():
    first = QueuePatient("z", mins(10), booked_at=mins(-60))
    assert numbers(plan(QueuePatient("a", mins(10), booked_at=mins(-30)), first)) == {
        "z": (1, 1),
        "a": (2, 2),
    }


def test_random_queues_keep_the_promises():
    rng = random.Random(7)
    for _ in range(3000):
        patients = []
        for i in range(rng.randint(1, 9)):
            appt, arrival = rng.randint(-300, 300), rng.choice([None, rng.randint(-60, 200)])
            stage = rng.choice([Stage.WAITING] * 6 + list(Stage))
            present = arrival is not None and arrival <= 0
            started = mins(rng.randint(-20, 0)) if stage == Stage.IN_PROGRESS else None
            patients.append(
                QueuePatient(str(i), mins(appt), stage, present, mins(arrival), started)
            )
        places = plan(*patients)
        assert set(places) == {p.id for p in patients}
        waiting = [p for p in patients if p.stage == Stage.WAITING]
        held = [places[p.id].number for p in waiting]
        assert sorted(places[p.id].new_number for p in waiting) == sorted(held)
        starts = [places[k].expected_start for k in order(places) if places[k].expected_start]
        assert all(b - a >= CONSULTATION for a, b in pairwise(starts))
        for p in waiting:
            start = places[p.id].expected_start
            assert start is None or start >= max(
                NOW, p.arrival or p.scheduled_at if not p.present else NOW
            )
            assert start is not None or not p.present


def test_lateness():
    assert late_by(coming("a", 10, 28), NOW) == timedelta(minutes=18)
    assert late_by(coming("a", -20), NOW) == timedelta(minutes=20)
    assert late_by(here("a", -20), NOW) == timedelta()  # older record, time not known


async def queue_of(client, headers, area="staff"):
    body = (await client.get(f"/{area}/dashboard", headers=headers)).json()
    return {a["patient_name"]: a["queue"] for a in body["appointments"]}


async def test_demo_shows_every_kind_of_patient(client, login):
    q = await queue_of(client, await login("reception"))
    assert (q["Devika Pillai"]["number"], q["Devika Pillai"]["new_number"]) == (1, None)
    om, nisha, pooja = q["Om Prakash"], q["Nisha Verma"], q["Pooja Reddy"]
    assert (om["minutes_late"], om["is_late"]) == (27, True)
    assert (om["number"], om["new_number"]) == (4, 5)
    # Came early, so goes before Om, who came late.
    assert (nisha["number"], nisha["new_number"], nisha["is_late"]) == (7, 4, False)
    # Overdue without news: behind everyone Dr. Bansal expects.
    assert pooja["is_late"] and pooja["expected_start"] is None
    assert pooja["new_number"] == 20


async def test_late_arrival_gets_a_new_number(client, login, router):
    router.duration_s = 40 * 60
    patient, doctor = await login("vikram"), await login("dr.mehra")
    base = "/patient/appointments/demo-appt-vikram"
    assert (await queue_of(client, doctor, "doctor"))["Vikram Singh"]["new_number"] == 2
    await client.post(f"{base}/tracking", json={"consent": True}, headers=patient)
    here = {"lat": 28.5, "lng": 77.3, "accuracy_m": 9, "source": "device"}
    await client.post(f"{base}/location", json=here, headers=patient)
    q = await queue_of(client, doctor, "doctor")
    assert q["Vikram Singh"]["number"] == 2
    assert q["Vikram Singh"]["new_number"] == 3
    assert q["Vikram Singh"]["is_late"]
    assert q["Rohan Das"]["new_number"] == 2


async def test_check_in_records_arrival_and_undo_erases_it(client, clock, login):
    staff = await login("reception")
    url = "/staff/appointments/demo-appt-vikram/status"
    clock.advance(minutes=30)
    await client.patch(url, json={"status": "checked_in"}, headers=staff)
    vikram = (await queue_of(client, staff))["Vikram Singh"]
    assert vikram["arrived_at"] and vikram["minutes_late"] in (20, 21) and vikram["is_late"]
    await client.patch(url, json={"status": "scheduled"}, headers=staff)
    vikram = (await queue_of(client, staff))["Vikram Singh"]
    assert vikram["arrived_at"] is None


async def test_numbers_do_not_change_when_early_visits_leave_the_screen(client, clock, login):
    doctor = await login("dr.mehra")
    before = (await queue_of(client, doctor, "doctor"))["Joseph Mathew"]["number"]
    clock.advance(hours=5, minutes=30)  # Neha's visit is now more than 6 hours ago
    after = await queue_of(client, doctor, "doctor")
    assert "Neha Kapoor" not in after
    assert after["Joseph Mathew"]["number"] == before


async def test_records_from_before_this_feature(client, app, login):
    await app.state.db.appointments.update_many(
        {}, {"$unset": {"arrived_at": "", "started_at": ""}}
    )
    q = await queue_of(client, await login("reception"))
    assert q["Om Prakash"]["is_late"] is False
    assert q["Manoj Tiwari"]["expected_start"] is None


HOSPITAL_DOOR = {"lat": 28.6304, "lng": 77.2177, "accuracy_m": 9, "source": "device"}
FAR = {"lat": 28.5, "lng": 77.3, "accuracy_m": 9, "source": "device"}


async def share(client, headers, position, name="vikram"):
    base = f"/patient/appointments/demo-appt-{name}"
    await client.post(f"{base}/tracking", json={"consent": True}, headers=headers)
    assert (await client.post(f"{base}/location", json=position, headers=headers)).is_success


async def test_arrival_time_is_when_they_reached_the_hospital(client, clock, login):
    staff, patient = await login("reception"), await login("vikram")
    clock.advance(minutes=30)
    await share(client, patient, HOSPITAL_DOOR)
    clock.advance(minutes=15)  # no position since, and nobody at the desk yet
    vikram = (await queue_of(client, staff))["Vikram Singh"]
    assert vikram["minutes_late"] in (20, 21) and vikram["is_late"]
    url = "/staff/appointments/demo-appt-vikram/status"
    await client.patch(url, json={"status": "checked_in"}, headers=staff)
    vikram = (await queue_of(client, staff))["Vikram Singh"]
    assert vikram["minutes_late"] in (20, 21)


async def test_late_patient_stays_late_when_the_signal_drops(client, clock, login, router):
    router.duration_s = 40 * 60
    doctor = await login("dr.mehra")
    await share(client, await login("vikram"), FAR)
    clock.advance(minutes=3)
    vikram = (await queue_of(client, doctor, "doctor"))["Vikram Singh"]
    assert vikram["is_late"] and vikram["new_number"] == 3
    clock.advance(minutes=50)
    assert (await queue_of(client, doctor, "doctor"))["Vikram Singh"]["expected_start"] is None


async def test_no_show_by_mistake_keeps_the_arrival(client, clock, login):
    staff, url = await login("reception"), "/staff/appointments/demo-appt-om/status"
    before = (await queue_of(client, staff))["Om Prakash"]["arrived_at"]
    await client.patch(url, json={"status": "no_show"}, headers=staff)
    clock.advance(minutes=9)
    assert (await client.patch(url, json={"status": "checked_in"}, headers=staff)).is_success
    assert (await queue_of(client, staff))["Om Prakash"]["arrived_at"] == before


async def test_consultation_times(client, app, clock, login):
    doctor, url = await login("dr.mehra"), "/doctor/appointments/demo-appt-rohan/status"

    async def stored():
        return await app.state.db.appointments.find_one({"_id": "demo-appt-rohan"})

    await client.patch(url, json={"status": "in_progress"}, headers=doctor)
    first = await stored()
    assert first["arrived_at"] == first["started_at"] is not None
    clock.advance(minutes=9)
    await client.patch(url, json={"status": "checked_in"}, headers=doctor)
    back = await stored()
    assert (back["arrived_at"], back["started_at"]) == (first["arrived_at"], None)


async def test_doctor_is_not_blocked_by_a_forgotten_visit(client, app, clock, login):
    appointments = app.state.db.appointments
    await appointments.update_one(
        {"_id": "demo-appt-vikram"}, {"$set": {"scheduled_at": clock() - timedelta(hours=5)}}
    )
    await appointments.update_one({"_id": "demo-appt-rohan"}, {"$set": {"status": "checked_in"}})
    await appointments.delete_one({"_id": "demo-appt-neha"})
    body = (await client.get("/doctor/dashboard", headers=await login("dr.mehra"))).json()
    assert body["advice"]["appointment_id"] == "demo-appt-rohan"


async def test_consultation_length_is_a_setting(client, settings, login):
    async def gap():
        q = await queue_of(client, await login("reception"))
        starts = [
            datetime.fromisoformat(q[n]["expected_start"]) for n in ("Nisha Verma", "Om Prakash")
        ]
        return starts[1] - starts[0]

    assert await gap() == timedelta(minutes=15)
    settings.consultation_minutes = 20
    assert await gap() == timedelta(minutes=20)


async def test_seeding_leaves_out_names_that_real_people_use(app, clock, client, login):
    db = app.state.db
    await db.users.delete_one({"_id": "demo-arjun"})
    real = await add_user(db, "patient", "arjun", "Arjun Real", PASSWORD)
    await db.users.update_one({"_id": "demo-geeta"}, {"$set": {"phone": "+919876543210"}})
    await seed_demo_data(db, clock(), PASSWORD)
    assert (await db.users.find_one({"username": "arjun"}))["_id"] == real
    assert (await db.users.find_one({"_id": "demo-geeta"}))["phone"] == "+919876543210"
    q = await queue_of(client, await login("reception"))
    assert "Arjun Sethi" not in q and "Unknown patient" not in q


async def test_correcting_a_number_cancels_the_old_link(client, login):
    staff, base = await login("reception"), "/staff/appointments/demo-appt-zoya"
    phones = ("9876543210", "9876543211")
    await client.put(f"{base}/phone", json={"phone": phones[0]}, headers=staff)
    token = (await client.post(f"{base}/invite", headers=staff)).json()["token"]
    link = {"X-Visit-Token": token}
    assert (await client.get("/visit", headers=link)).status_code == 200
    await client.put(f"{base}/phone", json={"phone": phones[1]}, headers=staff)
    assert (await client.get("/visit", headers=link)).status_code != 200
