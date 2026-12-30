from datetime import timedelta

import pytest


@pytest.fixture
async def staff(login):
    return await login("reception")


@pytest.fixture
def details(clock):
    return {
        "name": " Tara  Sen ",
        "phone": "98765 43210",
        "doctor_id": "demo-dr.iyer",
        "scheduled_at": (clock() + timedelta(hours=1)).isoformat(),
        "demo_area": "Saket",
    }


async def test_staff_add_a_patient_who_can_be_asked_at_once(client, login, staff, details):
    options = (await client.get("/staff/patients/options", headers=staff)).json()
    assert {"id": "demo-dr.iyer", "name": "Dr. Arjun Iyer"} in options["doctors"]
    assert "Saket" in options["demo_areas"]

    r = await client.post("/staff/patients", json=details, headers=staff)
    assert r.status_code == 201, r.text
    new = r.json()["appointment_id"]
    row = next(a for a in r.json()["dashboard"]["appointments"] if a["id"] == new)
    assert (row["patient_name"], row["phone"]) == ("Tara Sen", "+919876543210")
    assert (row["doctor_name"], row["reason"]) == ("Dr. Arjun Iyer", "Consultation")

    token = (await client.post(f"/staff/appointments/{new}/invite", headers=staff)).json()["token"]
    visit = (await client.get("/visit", headers={"X-Visit-Token": token})).json()
    assert visit["demo_origin"] == {"lat": 28.5245, "lng": 77.2066}
    iyer = (await client.get("/doctor/dashboard", headers=await login("dr.iyer"))).json()
    assert new in [a["id"] for a in iyer["appointments"]]


async def test_a_returning_patient_is_not_duplicated(client, app, staff, details):
    for name in ("Tara Sen", "tara sen", "Ravi Sen"):  # the last shares the family's number
        r = await client.post("/staff/patients", json=details | {"name": name}, headers=staff)
        assert r.status_code == 201
    assert await app.state.db.users.count_documents({"phone": "+919876543210"}) == 2


async def test_doctors_add_only_their_own(client, login, details):
    mehra = await login("dr.mehra")
    options = (await client.get("/doctor/patients/options", headers=mehra)).json()
    assert [d["id"] for d in options["doctors"]] == ["demo-dr.mehra"]
    other = await client.post("/doctor/patients", json=details, headers=mehra)
    assert other.json()["error"]["code"] == "invalid_doctor"
    own = details | {"doctor_id": "demo-dr.mehra"}
    assert (await client.post("/doctor/patients", json=own, headers=mehra)).status_code == 201


async def test_bad_details_and_patients_are_refused(client, clock, login, staff, details):
    bad = {
        "invalid_name": {"name": "  "},
        "invalid_phone": {"phone": "123"},
        "invalid_doctor": {"doctor_id": "demo-vikram"},
        "invalid_time": {"scheduled_at": (clock() - timedelta(days=1)).isoformat()},
        "invalid_area": {"demo_area": "Atlantis"},
    }
    for code, change in bad.items():
        r = await client.post("/staff/patients", json=details | change, headers=staff)
        assert (r.status_code, r.json()["error"]["code"]) == (422, code)
    patient = await login("vikram")
    r = await client.post("/staff/patients", json=details, headers=patient)
    assert r.status_code == 403


async def test_delete_erases_the_visit_and_an_unneeded_patient(client, app, staff, details):
    db, ids = app.state.db, []
    for _ in range(2):  # one patient, two appointments
        r = await client.post("/staff/patients", json=details, headers=staff)
        ids.append(r.json()["appointment_id"])
    r = await client.post(f"/staff/appointments/{ids[0]}/invite", headers=staff)
    link = {"X-Visit-Token": r.json()["token"]}
    await client.post("/visit/tracking", json={"consent": True}, headers=link)

    async def delete(*which):
        body = {"appointment_ids": list(which)}
        return await client.post("/staff/appointments/delete", json=body, headers=staff)

    r = await delete(ids[0])
    left = [a["id"] for a in r.json()["appointments"]]
    assert ids[0] not in left and ids[1] in left
    assert (await client.get("/visit", headers=link)).status_code == 410
    assert await db.tracking_sessions.count_documents({}) == 0
    assert await db.users.count_documents({"name": "Tara Sen"}) == 1

    assert (await delete(ids[0], ids[1])).status_code == 200  # the first is already gone
    assert await db.users.count_documents({"name": "Tara Sen"}) == 0
    assert (await delete()).status_code == 422


async def test_delete_stays_within_reach(client, app, login):
    url, body = "/doctor/appointments/delete", {"appointment_ids": ["demo-appt-vikram"]}
    await client.post(url, json=body, headers=await login("dr.iyer"))
    assert await app.state.db.appointments.count_documents({"_id": "demo-appt-vikram"}) == 1
    for path in (url, "/staff/appointments/delete"):
        r = await client.post(path, json=body, headers=await login("vikram"))
        assert r.status_code == 403
    await client.post(url, json=body, headers=await login("dr.mehra"))
    assert await app.state.db.appointments.count_documents({"_id": "demo-appt-vikram"}) == 0
