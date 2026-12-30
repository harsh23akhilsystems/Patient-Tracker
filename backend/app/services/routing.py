"""Road routing. Services depend on the RoutingProvider protocol, so OSRM can be
swapped for a self-hosted or commercial engine without touching them."""

import asyncio
import logging
import time
from dataclasses import dataclass
from typing import Protocol

import httpx

from app.domain.geo import Coordinates

logger = logging.getLogger(__name__)


class RoutingUnavailable(Exception):
    """No road route could be obtained."""


@dataclass(frozen=True)
class RoadRoute:
    distance_m: float
    duration_s: float
    path: list[list[float]]  # [[lat, lng], ...]


class RoutingProvider(Protocol):
    async def route(self, origin: Coordinates, destination: Coordinates) -> RoadRoute: ...


class OsrmRouter:
    def __init__(
        self, client: httpx.AsyncClient, base_url: str, timeout_s: float, min_interval_s: float
    ):
        self._client = client
        self._base_url = base_url.rstrip("/")
        self._timeout_s = timeout_s
        self._min_interval_s = min_interval_s
        self._lock = asyncio.Lock()
        self._last_call = float("-inf")

    async def route(self, origin: Coordinates, destination: Coordinates) -> RoadRoute:
        try:
            # The timeout covers queueing too, so a backlog cannot pile up.
            async with asyncio.timeout(self._timeout_s):
                await self._wait_for_slot()
                return await self._fetch(origin, destination)
        except (TimeoutError, httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
            logger.warning("OSRM request failed: %s", type(exc).__name__)
            raise RoutingUnavailable from exc

    async def _wait_for_slot(self) -> None:
        """The public demo server allows at most one request per second."""
        async with self._lock:
            wait = self._last_call + self._min_interval_s - time.monotonic()
            if wait > 0:
                await asyncio.sleep(wait)
            self._last_call = time.monotonic()

    async def _fetch(self, origin: Coordinates, destination: Coordinates) -> RoadRoute:
        points = f"{origin.lng:.6f},{origin.lat:.6f};{destination.lng:.6f},{destination.lat:.6f}"
        response = await self._client.get(
            f"{self._base_url}/route/v1/driving/{points}",
            params={"overview": "simplified", "geometries": "geojson"},
        )
        # OSRM reports "NoRoute" and similar as HTTP 400 with a JSON code.
        response.raise_for_status()
        body = response.json()
        if body["code"] != "Ok":
            raise ValueError(body["code"])
        best = body["routes"][0]
        return RoadRoute(
            distance_m=float(best["distance"]),
            duration_s=float(best["duration"]),
            path=[[lat, lng] for lng, lat in best["geometry"]["coordinates"]],
        )
