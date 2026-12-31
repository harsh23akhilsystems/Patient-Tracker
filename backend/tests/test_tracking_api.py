import pytest

from app.demo.data import PATIENTS

APPT = "/patient/appointments/demo-appt-vikram"
HERE = {"lat": 28.5708, "lng": 77.3261, "accuracy_m": 12, "source": "device"}


@pytest.fixture
async def patient(login):
    return await login("vikram")


@pytest.fixture
async def doctor(login):
    return await login("dr.mehra")


async def start(client, headers):
    r = await client.post(f"{APPT}/tracking", json={"consent": True}, headers=headers)
    assert r.status_code == 201, r.text


async def send(client, headers, **changes):
    return await client.post(f"{APPT}/location", json=HERE | changes, headers=headers)


async def doctor_sees(client, headers, appointment_id="demo-appt-vikram"):
    body = (await client.get("/doctor/dashboard", headers=headers)).json()
    return next(a for a in body["appointments"] if a["id"] == appointment_id)


async def test_full_flow(client, patient, doctor):
    assert (await doctor_sees(client, doctor))["tracking"]["state"] == "not_sharing"
    await start(client, patient)
    assert (await doctor_sees(client, doctor))["tracking"]["state"] == "awaiting_fix"

    assert (await send(client, patient)).status_code == 200
    seen = await doctor_sees(client, doctor)
    assert seen["tracking"]["state"] == "live"
    assert seen["tracking"]["location"]["lat"] == HERE["lat"]
    assert seen["tracking"]["route"]["distance_m"] == 9000
    # Due in 10 min, 20 min away: 10 min late.
    assert seen["assessment"]["classification"] == "delayed"
    assert seen["assessment"]["minutes_late"] == pytest.approx(10, abs=1)

    stopped = await client.delete(f"{APPT}/tracking", headers=patient)
    assert stopped.json()["tracking"]["state"] == "not_sharing"
    after = await doctor_sees(client, doctor)
    assert after["tracking"]["location"] is None and after["tracking"]["route"] is None


async def test_coordinates_erased_and_consent_logged(client, app, patient):
    await start(client, patient)
    await send(client, patient)
    await client.delete(f"{APPT}/tracking", headers=patient)
    assert await app.state.db.tracking_sessions.count_documents({}) == 0
    events = await app.state.db.consent_events.find({}, {"_id": 0}).to_list()
    assert [e["action"] for e in events] == ["granted", "withdrawn"]
    assert all("lat" not in e for e in events)


@pytest.mark.parametrize("body", [{}, {"consent": False}, {"consent": "no"}])
async def test_explicit_consent_required(client, patient, body):
    r = await client.post(f"{APPT}/tracking", json=body, headers=patient)
    assert r.status_code == 422


async def test_location_refused_without_session(client, patient, router):
    r = await send(client, patient)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "tracking_inactive")
    assert router.calls == 0


@pytest.mark.parametrize(
    "bad",
    [{"lat": 91}, {"lng": -181}, {"accuracy_m": -1}, {"lat": "x"}, {"source": "gps"},
     {"fix_age_s": -5}, {"extra": 1}],
)  # fmt: skip
async def test_invalid_locations_rejected(client, patient, bad):
    await start(client, patient)
    r = await send(client, patient, **bad)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "validation_error"


async def test_session_expires(client, clock, patient, doctor):
    await start(client, patient)
    await send(client, patient)
    clock.advance(minutes=121)
    assert (await send(client, patient)).status_code == 409
    seen = await doctor_sees(client, doctor)
    assert seen["tracking"]["state"] == "not_sharing"
    assert seen["tracking"]["location"] is None


async def test_ttl_index_exists(app):
    info = await app.state.db.tracking_sessions.index_information()
    assert info["expires_at_1"]["expireAfterSeconds"] == 0


async def test_stale_position_gives_no_eta(client, clock, patient, doctor):
    await start(client, patient)
    await send(client, patient)
    clock.advance(seconds=100)
    seen = await doctor_sees(client, doctor)
    assert seen["tracking"]["state"] == "stale"
    assert seen["tracking"]["location"] is not None
    assert seen["tracking"]["route"] is None
    assert seen["assessment"]["classification"] == "unknown"


async def test_old_fix_is_stale_on_arrival(client, patient):
    await start(client, patient)
    r = await send(client, patient, fix_age_s=300)
    assert r.json()["tracking"]["state"] == "stale"


async def test_routing_failure_is_reported_then_recovers(client, clock, router, patient):
    router.fail = True
    await start(client, patient)
    t = (await send(client, patient)).json()["tracking"]
    assert (t["state"], t["routing_status"], t["route"]) == ("live", "unavailable", None)
    assert 11_000 < t["straight_line_m"] < 14_000

    router.fail = False
    t = (await send(client, patient)).json()["tracking"]
    assert t["routing_status"] == "ok"

    # A recent good route survives a brief outage, but not a long one.
    router.fail = True
    clock.advance(seconds=70)
    t = (await send(client, patient)).json()["tracking"]
    assert t["routing_status"] == "unavailable" and t["route"]
    clock.advance(seconds=300)
    assert (await send(client, patient)).json()["tracking"]["route"] is None


async def test_routes_recomputed_only_when_needed(client, clock, router, patient):
    await start(client, patient)
    await send(client, patient)
    await send(client, patient, lat=HERE["lat"] + 0.0001)  # ~11 m
    assert router.calls == 1
    await send(client, patient, lat=HERE["lat"] + 0.001)  # ~111 m
    assert router.calls == 2
    clock.advance(seconds=61)
    await send(client, patient, lat=HERE["lat"] + 0.001)
    assert router.calls == 3


async def test_route_after_stop_does_not_resurrect_session(client, app, router, patient):
    await start(client, patient)
    original = router.route

    async def stop_midway(origin, destination):
        await client.delete(f"{APPT}/tracking", headers=patient)
        return await original(origin, destination)

    router.route = stop_midway
    r = await send(client, patient)
    assert r.json()["tracking"]["state"] == "not_sharing"
    assert await app.state.db.tracking_sessions.count_documents({}) == 0


async def test_simulated_source_is_labelled_and_gated(client, settings, patient, doctor):
    await start(client, patient)
    await send(client, patient, source="simulated")
    assert (await doctor_sees(client, doctor))["tracking"]["location"]["source"] == "simulated"
    settings.demo_mode = False
    assert (await send(client, patient, source="simulated")).status_code == 403


async def test_other_patients_and_doctors_cannot_reach_it(client, login, patient):
    await start(client, patient)
    await send(client, patient)
    rohan, iyer = await login("rohan"), await login("dr.iyer")
    assert (await send(client, rohan)).status_code == 404
    assert (await client.delete(f"{APPT}/tracking", headers=rohan)).status_code == 404
    listed = (await client.get("/doctor/dashboard", headers=iyer)).json()["appointments"]
    own = {f"demo-appt-{p[0]}" for p in PATIENTS if p[2] == "dr.iyer"}
    assert {a["id"] for a in listed} == own
    r = await client.patch(
        "/doctor/appointments/demo-appt-vikram/status",
        json={"status": "checked_in"},
        headers=iyer,
    )
    assert r.status_code == 404


async def test_check_in_ends_tracking(client, app, patient, doctor):
    await start(client, patient)
    await send(client, patient)
    url = "/doctor/appointments/demo-appt-vikram/status"
    r = await client.patch(url, json={"status": "checked_in"}, headers=doctor)
    assert r.status_code == 200
    assert r.json()["advice"]["action"] == "see_now"
    assert await app.state.db.tracking_sessions.count_documents({}) == 0
    again = await client.post(f"{APPT}/tracking", json={"consent": True}, headers=patient)
    assert again.status_code == 409
    done = await client.patch(url, json={"status": "completed"}, headers=doctor)
    assert done.status_code == 200
    bad = await client.patch(url, json={"status": "checked_in"}, headers=doctor)
    assert (bad.status_code, bad.json()["error"]["code"]) == (409, "invalid_transition")
