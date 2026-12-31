import pytest

from app.demo.data import PATIENTS

HERE = {"lat": 28.5708, "lng": 77.3261, "accuracy_m": 12, "source": "device"}


@pytest.fixture
async def staff(login):
    return await login("reception")


def status_url(patient: str) -> str:
    return f"/staff/appointments/demo-appt-{patient}/status"


async def test_staff_track_patients_of_every_doctor(client, login, staff):
    for name in ("vikram", "priya"):  # Dr. Mehra's and Dr. Iyer's patients
        headers = await login(name)
        base = f"/patient/appointments/demo-appt-{name}"
        await client.post(f"{base}/tracking", json={"consent": True}, headers=headers)
        await client.post(f"{base}/location", json=HERE, headers=headers)

    body = (await client.get("/staff/dashboard", headers=staff)).json()
    seen = {a["patient_name"]: a for a in body["appointments"]}
    assert len(seen) == len(PATIENTS)
    assert seen["Vikram Singh"]["doctor_name"] == "Dr. Kavita Mehra"
    assert seen["Priya Nair"]["doctor_name"] == "Dr. Arjun Iyer"
    for name in ("Vikram Singh", "Priya Nair"):
        assert seen[name]["tracking"]["location"]["lat"] == HERE["lat"]
        assert seen[name]["tracking"]["route"]["distance_m"] == 9000
    assert body["advice"] is None


async def test_staff_only_see_their_own_hospital(client, app, staff):
    await app.state.db.appointments.update_one(
        {"_id": "demo-appt-priya"}, {"$set": {"hospital_id": "elsewhere"}}
    )
    body = (await client.get("/staff/dashboard", headers=staff)).json()
    assert "Priya Nair" not in [a["patient_name"] for a in body["appointments"]]
    r = await client.patch(status_url("priya"), json={"status": "checked_in"}, headers=staff)
    assert r.status_code == 404


async def test_staff_check_in_but_do_not_run_consultations(client, login, staff):
    url = status_url("rohan")
    refused = await client.patch(url, json={"status": "in_progress"}, headers=staff)
    assert (refused.status_code, refused.json()["error"]["code"]) == (409, "invalid_transition")

    done = await client.patch(url, json={"status": "checked_in"}, headers=staff)
    assert done.status_code == 200
    rohan = next(a for a in done.json()["appointments"] if a["patient_name"] == "Rohan Das")
    assert set(rohan["allowed_statuses"]) == {"completed", "no_show", "scheduled"}

    doctor = await login("dr.mehra")
    r = await client.patch(
        "/doctor/appointments/demo-appt-rohan/status",
        json={"status": "in_progress"},
        headers=doctor,
    )
    assert r.status_code == 200
    undo = await client.patch(url, json={"status": "checked_in"}, headers=staff)
    assert undo.status_code == 409


async def test_staff_area_is_separate(client, login, staff):
    assert (await client.get("/staff/dashboard")).status_code == 401
    for username in ("vikram", "dr.mehra"):
        r = await client.get("/staff/dashboard", headers=await login(username))
        assert r.status_code == 403
    assert (await client.get("/doctor/dashboard", headers=staff)).status_code == 403
    assert (await client.get("/patient/appointments", headers=staff)).status_code == 403
