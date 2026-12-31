"""Drive several demo patients towards the hospital through the public API.

Every position is sent with source="simulated" and is labelled as such on the
dashboard. Needs the API running with DEMO_MODE=true.

Usage (from backend/): .venv/bin/python -m scripts.simulate [--speed 5] [--ticks 60]
Set API_PORT if the API is not on port 8000.
"""

import argparse
import asyncio
import os
import sys
from dataclasses import dataclass
from datetime import UTC, datetime

import httpx

from app.core.config import get_settings
from app.domain.geo import Coordinates, haversine_m
from app.repositories import AppointmentRepository, UserRepository
from app.repositories.database import create_client
from app.services.tracking import WINDOW_AFTER, WINDOW_BEFORE

TICK_SECONDS = 5
ROUTE_SECONDS = 1.3  # per patient: the public routing server allows one request a second
CRUISE_MPS = 8.0  # about 29 km/h, city driving


def advance(path: list[list[float]], metres: float) -> list[list[float]]:
    """Return the part of the path that remains after travelling `metres`."""
    for i in range(len(path) - 1):
        a, b = path[i], path[i + 1]
        leg = haversine_m(Coordinates(*a), Coordinates(*b))
        if metres < leg:
            f = metres / leg
            here = [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f]
            return [here, *path[i + 1 :]]
        metres -= leg
    return path[-1:]


async def travelling_patients(settings) -> list[str]:
    """Usernames with a current appointment and a simulated start point."""
    now = datetime.now(UTC)
    client = create_client(settings.mongodb_uri)
    try:
        db = client[settings.mongodb_db]
        ids = await AppointmentRepository(db).patients_to_simulate(
            now - WINDOW_BEFORE, now + WINDOW_AFTER
        )
        return [u["username"] for u in await UserRepository(db).who_sign_in(ids)]
    finally:
        await client.close()


async def is_patient_tracker(client: httpx.AsyncClient) -> bool:
    """Another project may use the port; it must not be sent our password."""
    try:
        return "tracking_max_minutes" in (await client.get("/config")).json()
    except (httpx.HTTPError, ValueError, TypeError):
        return False


@dataclass(frozen=True)
class Pace:
    step_m: float  # travelled between two updates
    tick_s: float
    ticks: int


async def start_sharing(client: httpx.AsyncClient, username: str, password: str):
    """Signs in and gives consent. Returns the login headers and the visit, or None."""
    login = await client.post("/auth/login", json={"username": username, "password": password})
    if login.is_error:  # for example a patient added with a password of their own
        print(f"{username}: {login.json()['error']['message']}")
        return None
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    listed = (await client.get("/patient/appointments", headers=headers)).json()
    visit = next((a for a in listed if a["status"] == "scheduled" and a["demo_origin"]), None)
    if not visit:
        print(f"{username}: no current appointment with a simulated start point")
        return None
    started = await client.post(
        f"/patient/appointments/{visit['id']}/tracking", json={"consent": True}, headers=headers
    )
    if started.is_error:
        print(f"{username}: {started.json()['error']['message']}")
        return None
    return headers, visit


async def drive(
    client: httpx.AsyncClient, username: str, password: str, pace: Pace, delay_s: float
) -> None:
    await asyncio.sleep(delay_s)  # take turns instead of all asking for a route at once
    sharing = await start_sharing(client, username, password)
    if not sharing:
        return
    headers, visit = sharing
    hospital, origin = visit["hospital"], visit["demo_origin"]
    path = [[origin["lat"], origin["lng"]]]
    on_road = arrived = False
    for _ in range(pace.ticks):
        try:
            response = await client.post(
                f"/patient/appointments/{visit['id']}/location",
                headers=headers,
                json={
                    "lat": path[0][0],
                    "lng": path[0][1],
                    "accuracy_m": 10,
                    "source": "simulated",
                },
            )
        except httpx.TransportError:  # such as an API that is just restarting
            print(f"{username}: the API did not answer, trying again")
            await asyncio.sleep(pace.tick_s)
            continue
        if response.is_error:
            print(f"{username}: stopped ({response.json()['error']['message']})")
            return
        view = response.json()
        route = view["tracking"]["route"]
        if route and not on_road:
            path, on_road = route["path"] + [[hospital["lat"], hospital["lng"]]], True
        distance = f"{route['distance_m'] / 1000:.1f} km" if route else "no route"
        if not arrived:
            print(f"{username:8} {view['classification']:14} {distance}")
        # Keep sending from the hospital: a position that gets old no longer counts as live.
        arrived = view["classification"] == "arrived"
        await asyncio.sleep(pace.tick_s)
        if on_road:
            path = advance(path, pace.step_m)


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    port = os.environ.get("API_PORT", "8000")
    parser.add_argument("--api", default=f"http://127.0.0.1:{port}/api")
    parser.add_argument("--patients", help="usernames, comma separated (default: everyone)")
    parser.add_argument("--speed", type=float, default=2.0, help="multiple of city driving speed")
    parser.add_argument("--ticks", type=int, default=240, help="position updates per patient")
    args = parser.parse_args()
    settings = get_settings()
    password = settings.demo_password
    if not password:
        sys.exit("DEMO_PASSWORD is not set in backend/.env.")
    if args.patients:
        names = [name.strip() for name in args.patients.split(",")]
    else:
        names = await travelling_patients(settings)
    if not names:
        sys.exit("No current appointments. Run: .venv/bin/python -m scripts.seed")
    tick_s = max(TICK_SECONDS, len(names) * ROUTE_SECONDS)
    pace = Pace(CRUISE_MPS * args.speed * tick_s, tick_s, args.ticks)
    async with httpx.AsyncClient(base_url=args.api, timeout=20) as client:
        if not await is_patient_tracker(client):
            sys.exit(f"Patient Tracker is not running at {args.api}. Start it, or set API_PORT.")
        await asyncio.gather(
            *(
                drive(client, name, password.get_secret_value(), pace, i * ROUTE_SECONDS)
                for i, name in enumerate(names)
            )
        )


if __name__ == "__main__":
    asyncio.run(main())
