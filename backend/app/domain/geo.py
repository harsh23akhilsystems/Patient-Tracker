from dataclasses import dataclass
from math import asin, cos, radians, sin, sqrt


@dataclass(frozen=True)
class Coordinates:
    lat: float
    lng: float


def haversine_m(a: Coordinates, b: Coordinates) -> float:
    """Straight-line distance in metres."""
    dlat, dlng = radians(b.lat - a.lat), radians(b.lng - a.lng)
    h = sin(dlat / 2) ** 2 + cos(radians(a.lat)) * cos(radians(b.lat)) * sin(dlng / 2) ** 2
    return 2 * 6_371_000 * asin(sqrt(h))
