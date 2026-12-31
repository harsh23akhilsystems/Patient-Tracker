import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import pytest

from app.core.config import Settings
from app.domain.geo import Coordinates
from app.main import create_app
from app.repositories.demo import seed_demo_data
from app.services.accounts import AccountService
from app.services.routing import RoadRoute, RoutingUnavailable
from scripts.manage import account_service

PASSWORD = "test-password-only"


class Clock:
    """Real time plus an offset the test can move forward."""

    def __init__(self):
        self.offset = timedelta()

    def __call__(self) -> datetime:
        return datetime.now(UTC) + self.offset

    def advance(self, **kwargs) -> None:
        self.offset += timedelta(**kwargs)


class FakeRouter:
    def __init__(self):
        self.duration_s, self.fail, self.calls = 1200.0, False, 0

    async def route(self, origin: Coordinates, destination: Coordinates) -> RoadRoute:
        self.calls += 1
        if self.fail:
            raise RoutingUnavailable
        path = [[origin.lat, origin.lng], [destination.lat, destination.lng]]
        return RoadRoute(9000.0, self.duration_s, path)


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        _env_file=None,
        mongodb_uri=os.environ.get("TEST_MONGODB_URI", "mongodb://127.0.0.1:27018"),
        # Unique throwaway database: never the development one, safe in parallel.
        mongodb_db=f"patient_tracker_test_{uuid4().hex[:12]}",
        jwt_secret="t" * 40,
        demo_mode=True,
        log_level="WARNING",
        public_url_file=tmp_path / "public_url",
    )


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def router() -> FakeRouter:
    return FakeRouter()


@pytest.fixture
async def app(settings, clock, router):
    app = create_app(settings, router, clock)
    async with app.router.lifespan_context(app):
        await seed_demo_data(app.state.db, clock(), PASSWORD)
        yield app
        await app.state.db.client.drop_database(settings.mongodb_db)


@pytest.fixture
def accounts(app, clock) -> AccountService:
    return account_service(app.state.db, clock)


@pytest.fixture
async def client(app):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test/api") as c:
        yield c


@pytest.fixture
def login(client):
    async def _login(username: str) -> dict:
        r = await client.post("/auth/login", json={"username": username, "password": PASSWORD})
        assert r.status_code == 200, r.text
        return {"Authorization": f"Bearer {r.json()['access_token']}"}

    return _login
