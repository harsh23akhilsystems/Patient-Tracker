import pytest

from app.repositories.repositories import TrackingRepository

HERE = {"lat": 28.5708, "lng": 77.3261, "accuracy_m": 12, "source": "device"}
ROLES = [("staff", "reception"), ("doctor", "dr.mehra")]


def url(role: str, action: str, patient: str = "rohan") -> str:
    return f"/{role}/appointments/demo-appt-{patient}/{action}"


def find(response, name: str = "Rohan Das") -> dict:
    assert response.status_code == 200, response.text
    return next(a for a in response.json()["appointments"] if a["patient_name"] == name)


@pytest.mark.parametrize(("role", "username"), ROLES)
@pytest.mark.parametrize("before", ["scheduled", "checked_in"])
async def test_complete_and_undo_restores_the_status(client, login, role, username, before):
    headers = await login(username)
    if before != "scheduled":
        await client.patch(url(role, "status"), json={"status": before}, headers=headers)

    done = find(
        await client.patch(url(role, "status"), json={"status": "completed"}, headers=headers)
    )
    assert (done["status"], done["allowed_statuses"]) == ("completed", [])
    assert done["completed_at"] is not None

    undone = find(await client.post(url(role, "reopen"), headers=headers))
    assert (undone["status"], undone["completed_at"]) == (before, None)


async def test_staff_finish_a_started_consultation(client, login):
    doctor, staff = await login("dr.mehra"), await login("reception")
    await client.patch(url("doctor", "status"), json={"status": "in_progress"}, headers=doctor)
    done = await client.patch(url("staff", "status"), json={"status": "completed"}, headers=staff)
    assert find(done)["status"] == "completed"
    assert find(await client.post(url("staff", "reopen"), headers=staff))["status"] == "in_progress"


async def test_completing_stops_tracking_and_undo_does_not_resume_it(client, app, login):
    patient, staff = await login("rohan"), await login("reception")
    base = "/patient/appointments/demo-appt-rohan"
    await client.post(f"{base}/tracking", json={"consent": True}, headers=patient)
    await client.post(f"{base}/location", json=HERE, headers=patient)

    await client.patch(url("staff", "status"), json={"status": "completed"}, headers=staff)
    assert await app.state.db.tracking_sessions.count_documents({}) == 0
    undone = find(await client.post(url("staff", "reopen"), headers=staff))
    assert undone["tracking"]["state"] == "not_sharing"
    again = await client.post(f"{base}/tracking", json={"consent": True}, headers=patient)
    assert again.status_code == 201


async def test_refusals(client, app, login):
    staff, other = await login("reception"), await login("dr.iyer")
    not_done = await client.post(url("staff", "reopen"), headers=staff)
    assert (not_done.status_code, not_done.json()["error"]["code"]) == (409, "not_completed")

    await client.patch(url("staff", "status"), json={"status": "no_show"}, headers=staff)
    absent = await client.patch(url("staff", "status"), json={"status": "completed"}, headers=staff)
    assert absent.status_code == 409

    # Neha is Dr. Mehra's patient, and already completed in the demo data.
    assert (await client.post(url("doctor", "reopen", "neha"), headers=other)).status_code == 404
    assert (await client.post(url("staff", "reopen", "neha"))).status_code == 401
    await app.state.db.appointments.update_one(
        {"_id": "demo-appt-neha"}, {"$set": {"hospital_id": "elsewhere"}}
    )
    assert (await client.post(url("staff", "reopen", "neha"), headers=staff)).status_code == 404


async def test_undo_of_a_visit_without_a_saved_status(client, app, login):
    await app.state.db.appointments.update_one(
        {"_id": "demo-appt-neha"}, {"$unset": {"completed_from": ""}}
    )
    r = await client.post(url("staff", "reopen", "neha"), headers=await login("reception"))
    assert find(r, "Neha Kapoor")["status"] == "checked_in"


async def test_second_person_is_told_it_is_already_done(client, login):
    staff = await login("reception")
    for expected in (200, 409):
        r = await client.patch(url("staff", "status"), json={"status": "completed"}, headers=staff)
        assert r.status_code == expected
    assert r.json()["error"]["message"] == "This appointment is already completed."


async def test_allow_at_the_moment_of_completion_does_not_track(client, app, login, monkeypatch):
    patient = await login("rohan")
    real_start = TrackingRepository.start

    async def completed_meanwhile(self, *args):
        await app.state.db.appointments.update_one(
            {"_id": "demo-appt-rohan"}, {"$set": {"status": "completed"}}
        )
        return await real_start(self, *args)

    monkeypatch.setattr(TrackingRepository, "start", completed_meanwhile)
    base = "/patient/appointments/demo-appt-rohan"
    r = await client.post(f"{base}/tracking", json={"consent": True}, headers=patient)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "appointment_closed")
    assert await app.state.db.tracking_sessions.count_documents({}) == 0


@pytest.mark.parametrize("then", ["send", "undo"])
async def test_leftover_sharing_is_ended(client, app, login, then):
    """As if the server had stopped between completing the visit and ending the session."""
    patient, staff = await login("rohan"), await login("reception")
    base = "/patient/appointments/demo-appt-rohan"
    await client.post(f"{base}/tracking", json={"consent": True}, headers=patient)
    await app.state.db.appointments.update_one(
        {"_id": "demo-appt-rohan"}, {"$set": {"status": "completed"}}
    )
    if then == "send":
        r = await client.post(f"{base}/location", json=HERE, headers=patient)
        assert (r.status_code, r.json()["error"]["code"]) == (409, "tracking_inactive")
    else:
        undone = find(await client.post(url("staff", "reopen"), headers=staff))
        assert undone["tracking"]["state"] == "not_sharing"
    assert await app.state.db.tracking_sessions.count_documents({}) == 0
    actions = [e["action"] async for e in app.state.db.consent_events.find().sort("at", 1)]
    assert actions == ["granted", "ended_by_visit"]
