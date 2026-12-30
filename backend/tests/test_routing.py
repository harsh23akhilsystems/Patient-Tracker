import asyncio
import time

import httpx
import pytest

from app.domain.geo import Coordinates, haversine_m
from app.services.routing import OsrmRouter, RoutingUnavailable

A, B = Coordinates(28.57, 77.32), Coordinates(28.63, 77.21)
OK = {
    "code": "Ok",
    "routes": [
        {
            "distance": 1234.5,
            "duration": 300,
            "geometry": {"coordinates": [[77.32, 28.57], [77.21, 28.63]]},
        }
    ],
}


def make_router(handler, timeout=1.0, interval=0.0):
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return OsrmRouter(client, "http://osrm", timeout, interval)


async def test_parses_route_and_sends_lng_lat_order():
    seen = []

    def handler(request):
        seen.append(request.url.path)
        return httpx.Response(200, json=OK)

    route = await make_router(handler).route(A, B)
    assert (route.distance_m, route.duration_s) == (1234.5, 300)
    assert route.path == [[28.57, 77.32], [28.63, 77.21]]
    assert seen == ["/route/v1/driving/77.320000,28.570000;77.210000,28.630000"]


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(400, json={"code": "NoRoute"}),
        httpx.Response(429),
        httpx.Response(200, text="<html>busy</html>"),
        httpx.Response(200, json={"code": "Ok", "routes": []}),
        httpx.Response(200, json=[]),
    ],
)
async def test_bad_responses_become_routing_unavailable(response):
    with pytest.raises(RoutingUnavailable):
        await make_router(lambda _: response).route(A, B)


async def test_network_error_and_timeout():
    def refuse(request):
        raise httpx.ConnectError("refused", request=request)

    async def hang(_):
        await asyncio.sleep(5)

    for handler in (refuse, hang):
        with pytest.raises(RoutingUnavailable):
            await make_router(handler, timeout=0.1).route(A, B)


async def test_requests_are_spaced():
    router = make_router(lambda _: httpx.Response(200, json=OK), interval=0.1)
    start = time.monotonic()
    await asyncio.gather(*(router.route(A, B) for _ in range(3)))
    assert time.monotonic() - start >= 0.19


def test_haversine():
    one_degree = haversine_m(Coordinates(0, 0), Coordinates(1, 0))
    assert one_degree == pytest.approx(111_195, rel=0.001)
