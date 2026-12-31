import pytest

from app.domain.phone import normalize_phone
from app.repositories.demo import seed_demo_data
from tests.conftest import PASSWORD

HERE = {"lat": 28.5708, "lng": 77.3261, "accuracy_m": 12, "source": "device"}
VIKRAM = "/staff/appointments/demo-appt-vikram"
PLACE = {"name": "City Clinic", "address": "12 Mall Road", "lat": 28.7, "lng": 77.1}


@pytest.fixture
async def staff(login):
    return await login("reception")


async def invite(client, staff, base=VIKRAM) -> dict:
    await client.put(f"{base}/phone", json={"phone": "98765 43210"}, headers=staff)
    r = await client.post(f"{base}/invite", headers=staff)
    assert r.status_code == 201, r.text
    return {"X-Visit-Token": r.json()["token"]}


async def row(client, staff, name="Vikram Singh") -> dict:
    body = (await client.get("/staff/dashboard", headers=staff)).json()
    return next(a for a in body["appointments"] if a["patient_name"] == name)


async def test_tracking_starts_only_when_the_patient_allows(client, staff):
    link = await invite(client, staff)
    opened = (await client.get("/visit", headers=link)).json()
    assert opened["tracking"]["state"] == "not_sharing"
    assert "Cardiology" not in opened["reason"]  # links can be forwarded
    refused = await client.post("/visit/location", json=HERE, headers=link)
    assert refused.status_code == 409

    no_consent = await client.post("/visit/tracking", json={"consent": False}, headers=link)
    assert no_consent.status_code == 422
    allowed = await client.post("/visit/tracking", json={"consent": True}, headers=link)
    assert allowed.status_code == 201
    await client.post("/visit/location", json=HERE, headers=link)
    seen = await row(client, staff)
    assert seen["phone"] == "+919876543210"
    assert seen["tracking"]["route"]["distance_m"] == 9000

    await client.delete("/visit/tracking", headers=link)
    assert (await row(client, staff))["tracking"]["state"] == "not_sharing"


async def test_decline_is_shown_and_can_be_changed(client, staff):
    link = await invite(client, staff)
    assert (await row(client, staff))["invite"]["declined"] is False
    assert (await client.post("/visit/decline", headers=link)).status_code == 204
    seen = await row(client, staff)
    assert seen["invite"]["declined"] is True
    assert seen["tracking"]["state"] == "not_sharing"
    await client.post("/visit/tracking", json={"consent": True}, headers=link)
    assert (await row(client, staff))["invite"]["declined"] is False


async def test_links_expire_and_are_replaced(client, app, clock, staff):
    old = await invite(client, staff)
    new = await invite(client, staff)
    assert (await client.get("/visit", headers=old)).status_code == 410
    assert (await client.get("/visit", headers=new)).status_code == 200
    assert (await client.get("/visit", headers={"X-Visit-Token": "guess"})).status_code == 410
    stored = await app.state.db.tracking_invites.find_one({})
    assert new["X-Visit-Token"] not in str(stored)
    clock.advance(hours=5)
    assert (await client.get("/visit", headers=new)).status_code == 410


async def test_links_use_the_public_address_while_shared(client, settings, staff):
    async def address():
        return (await client.get("/staff/dashboard", headers=staff)).json()["public_url"]

    assert await address() is None
    settings.public_url_file.write_text("https://a-b-c.trycloudflare.com\n")
    assert await address() == "https://a-b-c.trycloudflare.com"
    settings.public_url_file.unlink()
    assert await address() is None


async def test_who_may_ask(client, login, staff):
    missing = await client.post(f"{VIKRAM}/invite", headers=staff)
    assert missing.json()["error"]["code"] == "phone_missing"
    bad = await client.put(f"{VIKRAM}/phone", json={"phone": "123"}, headers=staff)
    assert bad.json()["error"]["code"] == "invalid_phone"

    mehra, iyer, patient = [await login(u) for u in ("dr.mehra", "dr.iyer", "vikram")]
    url = "/doctor/appointments/demo-appt-vikram"
    assert (await client.post(f"{url}/invite", headers=iyer)).status_code == 404
    assert (
        await client.put(f"{url}/phone", json={"phone": "9876543210"}, headers=iyer)
    ).status_code == 404
    assert (await client.post(f"{url}/invite", headers=patient)).status_code == 403
    await invite(client, mehra, url)

    await client.patch(f"{VIKRAM}/status", json={"status": "checked_in"}, headers=staff)
    closed = await client.post(f"{VIKRAM}/invite", headers=staff)
    assert closed.json()["error"]["code"] == "appointment_closed"


async def test_staff_move_the_hospital(client, app, clock, login, staff, router):
    link = await invite(client, staff)
    await client.post("/visit/tracking", json={"consent": True}, headers=link)
    await client.post("/visit/location", json=HERE, headers=link)
    assert router.calls == 1

    for username in ("vikram", "dr.mehra"):
        r = await client.put("/staff/hospital", json=PLACE, headers=await login(username))
        assert r.status_code == 403
    body = (await client.put("/staff/hospital", json=PLACE, headers=staff)).json()
    assert {k: body["hospital"][k] for k in PLACE} == PLACE
    # The distance to the old address is gone until the next position arrives.
    assert (await row(client, staff))["tracking"]["route"] is None
    await client.post("/visit/location", json=HERE, headers=link)
    assert router.calls == 2

    await seed_demo_data(app.state.db, clock(), PASSWORD)
    body = (await client.get("/staff/dashboard", headers=staff)).json()
    assert body["hospital"]["name"] == "City Clinic"
    assert (await row(client, staff))["phone"] == "+919876543210"


def test_phone_numbers():
    for text in ("9876543210", "098765-43210", "+91 98765 43210", "919876543210"):
        assert normalize_phone(text) == "+919876543210"
    assert normalize_phone("+44 7700 900123") == "+447700900123"
    for bad in ("", "12345", "1234567890", "+91 12345 67890", "98765x3210"):
        with pytest.raises(ValueError):
            normalize_phone(bad)
