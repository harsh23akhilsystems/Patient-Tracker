from datetime import timedelta

import pytest

from app.demo_data import PATIENTS, seed_demo_data
from app.demo_places import parse_place
from scripts.manage import (
    add_appointment,
    add_patient,
    add_user,
    easy_passwords,
    set_password,
)
from tests.conftest import PASSWORD

HERE = {"lat": 28.5708, "lng": 77.3261, "accuracy_m": 12, "source": "device"}


async def test_new_doctor_and_staff_see_how_far_a_new_patient_is(client, app, clock, login):
    db = app.state.db
    await add_user(db, "doctor", "Dr.Shah", "Dr. Asha Shah", PASSWORD)
    await add_user(db, "staff", "frontdesk", "Front Desk", PASSWORD)
    await add_user(db, "patient", "ravi", "Ravi Kumar", PASSWORD)
    visit = await add_appointment(
        db, "ravi", "dr.shah", clock() + timedelta(minutes=45), "Consultation"
    )
    await seed_demo_data(db, clock(), PASSWORD)  # resetting demo data must keep them

    ravi = await login("ravi")
    base = f"/patient/appointments/{visit}"
    await client.post(f"{base}/tracking", json={"consent": True}, headers=ravi)
    await client.post(f"{base}/location", json=HERE, headers=ravi)

    everyone = len(PATIENTS) + 1
    for username, role, count in (("dr.shah", "doctor", 1), ("frontdesk", "staff", everyone)):
        r = await client.get(f"/{role}/dashboard", headers=await login(username))
        seen = {a["patient_name"]: a for a in r.json()["appointments"]}
        assert len(seen) == count
        assert seen["Ravi Kumar"]["tracking"]["route"]["distance_m"] == 9000

    other = await client.get("/doctor/dashboard", headers=await login("dr.iyer"))
    assert "Ravi Kumar" not in [a["patient_name"] for a in other.json()["appointments"]]


async def test_bad_input_is_refused(app, clock):
    db = app.state.db
    with pytest.raises(ValueError, match="already taken"):
        await add_user(db, "staff", "RECEPTION", "Copy", PASSWORD)
    with pytest.raises(ValueError, match="Password must be"):
        await add_user(db, "staff", "new", "New", "short")
    with pytest.raises(ValueError, match="No doctor"):
        await add_appointment(db, "vikram", "reception", clock(), "Consultation")


async def test_guided_patient_gets_a_start_point(client, app, login, monkeypatch):
    # An unknown area and a bad number are asked again.
    who = ["Tara Sen", "", "12", "98765 43210"]
    answers = iter([*who, "Atlantis", "saket", "dr.iyer", "soon", "30", ""])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    await add_patient(app.state.db, PASSWORD)

    visits = await client.get("/patient/appointments", headers=await login("tara"))
    assert visits.json()[0]["demo_origin"] == {"lat": 28.5245, "lng": 77.2066}
    seen = (await client.get("/doctor/dashboard", headers=await login("dr.iyer"))).json()
    phones = {a["patient_name"]: a["phone"] for a in seen["appointments"]}
    assert phones["Tara Sen"] == "+919876543210"


def test_places():
    assert parse_place(" karol  BAGH ") == (28.6519, 77.1909)
    assert parse_place("28.61, 77.20") == (28.61, 77.20)
    for bad in ("Atlantis", "91, 77", "nan, 77", "28.6"):
        with pytest.raises(ValueError):
            parse_place(bad)


async def test_easy_passwords_are_found_and_changed(app, login, client, tmp_path):
    db, env = app.state.db, tmp_path / ".env"
    env.write_text("A=1\nDEMO_PASSWORD=old\nB=2\n")
    await add_user(db, "staff", "asha", "Asha", "ashaasha")
    assert await easy_passwords(db) == ["asha"]
    with pytest.raises(ValueError, match="12 to 200"):
        await set_password(db, "asha", "short", env)
    with pytest.raises(ValueError, match="No account"):
        await set_password(db, "nobody", "a-long-password", env)
    await set_password(db, "Asha", "a-long-password", env)
    assert await easy_passwords(db) == []
    assert "old" in env.read_text()

    await set_password(db, "demo", "another-long-one", env)
    assert env.read_text() == "A=1\nDEMO_PASSWORD=another-long-one\nB=2\n"
    body = {"username": "reception", "password": "another-long-one"}
    assert (await client.post("/auth/login", json=body)).status_code == 200
