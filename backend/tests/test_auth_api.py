import pytest

from app.core.config import Settings
from app.core.security import create_token
from tests.conftest import PASSWORD


async def test_health_and_config(client):
    assert (await client.get("/health")).json() == {"status": "ok"}
    assert (await client.get("/config")).json() == {"demo_mode": True, "tracking_max_minutes": 120}


async def test_login_never_returns_hash(client):
    body = {"username": "vikram", "password": PASSWORD}
    user = (await client.post("/auth/login", json=body)).json()["user"]
    assert user == {"name": "Vikram Singh", "username": "vikram", "role": "patient"}


async def test_bad_credentials_look_identical(client):
    results = [
        await client.post("/auth/login", json={"username": u, "password": "wrong"})
        for u in ("vikram", "nobody")
    ]
    assert [r.status_code for r in results] == [401, 401]
    assert results[0].json() == results[1].json()


async def test_login_throttled_after_repeated_failures(client):
    body = {"username": "rohan", "password": "wrong"}
    codes = [(await client.post("/auth/login", json=body)).status_code for _ in range(9)]
    assert codes == [401] * 8 + [429]


@pytest.mark.parametrize("path", ["/patient/appointments", "/doctor/dashboard"])
async def test_token_required(client, path):
    forged = create_token("demo-vikram", "x" * 40, 5)
    expired = create_token("demo-vikram", "t" * 40, -1)
    assert (await client.get(path)).status_code == 401
    for token in (forged, expired, "junk"):
        r = await client.get(path, headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 401


async def test_roles_are_separated(client, login):
    patient, doctor = await login("vikram"), await login("dr.mehra")
    assert (await client.get("/doctor/dashboard", headers=patient)).status_code == 403
    assert (await client.get("/patient/appointments", headers=doctor)).status_code == 403


def test_weak_secret_rejected():
    with pytest.raises(ValueError, match="at least 32"):
        Settings(_env_file=None, jwt_secret="short")
