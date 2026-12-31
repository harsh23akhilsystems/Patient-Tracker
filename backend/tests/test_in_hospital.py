import pytest

from app.demo.data import PATIENTS
from app.domain.appointments import AppointmentStatus as S
from app.domain.appointments import in_hospital
from app.repositories.demo import seed_demo_data, seed_demo_positions
from tests.conftest import PASSWORD


@pytest.mark.parametrize(
    ("status", "distance", "expected"),
    [
        (S.SCHEDULED, 50, True),
        (S.SCHEDULED, 50.1, False),
        (S.SCHEDULED, None, False),
        (S.CHECKED_IN, None, True),  # the desk has seen them
        (S.IN_PROGRESS, 900, True),
        (S.COMPLETED, 0, False),
        (S.NO_SHOW, 0, False),
    ],
)
def test_rule(status, distance, expected):
    assert in_hospital(status, distance, 50) is expected


async def seen_by_staff(client, headers):
    body = (await client.get("/staff/dashboard", headers=headers)).json()
    assert body["arrival_radius_m"] == 50
    return {a["patient_name"]: a for a in body["appointments"]}


async def test_moving_in_and_out(client, clock, login):
    staff, patient = await login("reception"), await login("vikram")
    base = "/patient/appointments/demo-appt-vikram"
    await client.post(f"{base}/tracking", json={"consent": True}, headers=patient)

    async def at(metres):
        here = {"lat": 28.6304 + metres / 111_195, "lng": 77.2177, "accuracy_m": 9}
        body = here | {"source": "device"}
        assert (await client.post(f"{base}/location", json=body, headers=patient)).is_success
        return (await seen_by_staff(client, staff))["Vikram Singh"]

    outside = await at(60)
    assert outside["in_hospital"] is False
    assert outside["tracking"]["straight_line_m"] == pytest.approx(60, abs=1)
    assert (await at(45))["in_hospital"] is True
    clock.advance(minutes=10)  # the phone was locked after arriving
    assert (await seen_by_staff(client, staff))["Vikram Singh"]["in_hospital"] is True
    assert (await at(60))["in_hospital"] is False


async def test_demo_has_20_patients_with_positions(client, app, clock, login):
    db = app.state.db
    # Near patients stay near when staff have moved the hospital.
    await db.hospitals.update_one(
        {"_id": "demo-hospital"}, {"$set": {"lat": 28.5, "lng": 77.1}, "$unset": {"demo": ""}}
    )
    for _ in range(2):  # can be repeated
        await seed_demo_data(db, clock(), PASSWORD)
        assert await seed_demo_positions(db, clock(), 120) == 10
    seen = await seen_by_staff(client, await login("reception"))
    assert len(seen) == len(PATIENTS) == 20
    here = {name for name, a in seen.items() if a["in_hospital"]}
    assert here == {"Aarav Khanna", "Sunil Yadav", "Om Prakash", "Nisha Verma", "Manoj Tiwari"}
    assert seen["Geeta Chauhan"]["tracking"]["straight_line_m"] == pytest.approx(90, abs=1)
    assert seen["Vikram Singh"]["tracking"]["state"] == "not_sharing"
