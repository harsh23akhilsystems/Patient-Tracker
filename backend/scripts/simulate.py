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
from datetime import UTC, datetime

import httpx

from app.core.config import get_settings
from app.domain.geo import Coordinates, haversine_m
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
    query = {
        "status": "scheduled",
        "demo_origin": {"$ne": None},
        "scheduled_at": {"$gte": now - WINDOW_BEFORE, "$lte": now + WINDOW_AFTER},
    }
    client = create_client(settings.mongodb_uri)
    try:
        db = client[settings.mongodb_db]
        ids = await db.appointments.distinct("patient_id", query)
        people = {"_id": {"$in": ids}, "link_only": {"$ne": True}}  # those can sign in
        return [u["username"] async for u in db.users.find(people)]
    finally:
        await client.close()


async def is_patient_tracker(client: httpx.AsyncClient) -> bool:
    """Another project may use the port; it must not be sent our password."""
    try:
        return "tracking_max_minutes" in (await client.get("/config")).json()
    except (httpx.HTTPError, ValueError, TypeError):
        return False


async def drive(
    client: httpx.AsyncClient,
    username: str,
    password: str,
    step_m: float,
    ticks: int,
    tick_s: float,
    delay_s: float,
) -> None:
    await asyncio.sleep(delay_s)  # take turns instead of all asking for a route at once
    login = await client.post("/auth/login", json={"username": username, "password": password})
    if login.is_error:  # for example a patient added with a password of their own
        print(f"{username}: {login.json()['error']['message']}")
        return
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    listed = (await client.get("/patient/appointments", headers=headers)).json()
    ready = [a for a in listed if a["status"] == "scheduled" and a["demo_origin"]]
    if not ready:
        print(f"{username}: no current appointment with a simulated start point")
        return
    appointment = ready[0]
    base = f"/patient/appointments/{appointment['id']}"
    hospital, origin = appointment["hospital"], appointment["demo_origin"]
    started = await client.post(f"{base}/tracking", json={"consent": True}, headers=headers)
    if started.is_error:
        print(f"{username}: {started.json()['error']['message']}")
        return

    path = [[origin["lat"], origin["lng"]]]
    on_road = False
    for _ in range(ticks):
        try:
            response = await client.post(
                f"{base}/location",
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
            await asyncio.sleep(tick_s)
            continue
        if response.is_error:
            print(f"{username}: stopped ({response.json()['error']['message']})")
            return
        view = response.json()
        route = view["tracking"]["route"]
        if route and not on_road:
            path, on_road = route["path"] + [[hospital["lat"], hospital["lng"]]], True
        distance = f"{route['distance_m'] / 1000:.1f} km" if route else "no route"
        print(f"{username:8} {view['classification']:14} {distance}")
        if view["classification"] == "arrived":
            return
        await asyncio.sleep(tick_s)
        if on_road:
            path = advance(path, step_m)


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
    step = CRUISE_MPS * args.speed * tick_s
    async with httpx.AsyncClient(base_url=args.api, timeout=20) as client:
        if not await is_patient_tracker(client):
            sys.exit(f"Patient Tracker is not running at {args.api}. Start it, or set API_PORT.")
        await asyncio.gather(
            *(
                drive(
                    client,
                    name,
                    password.get_secret_value(),
                    step,
                    args.ticks,
                    tick_s,
                    i * ROUTE_SECONDS,
                )
                for i, name in enumerate(names)
            )
        )


if __name__ == "__main__":
    asyncio.run(main())
