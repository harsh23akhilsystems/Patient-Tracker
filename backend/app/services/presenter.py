"""Turns stored documents into the tracking state and assessment shown to users.

Freshness is judged at read time, so data goes stale even if nothing new arrives.
"""

from datetime import datetime, timedelta

from app.core.config import Settings
from app.domain.appointments import AppointmentStatus
from app.domain.geo import Coordinates, haversine_m
from app.domain.intelligence import Assessment, PatientSignal, Rules, assess


def rules_from(settings: Settings) -> Rules:
    return Rules(
        arriving_soon=timedelta(minutes=settings.arriving_soon_minutes),
        delay_grace=timedelta(minutes=settings.delay_grace_minutes),
        consider_next_gap=timedelta(minutes=settings.consider_next_gap_minutes),
        arrival_radius_m=settings.arrival_radius_meters,
    )


def tracking_view(session: dict | None, hospital: dict, now: datetime, settings: Settings) -> dict:
    view = {
        "state": "not_sharing",
        "started_at": None,
        "expires_at": None,
        "location": None,
        "straight_line_m": None,
        "route": None,
        "routing_status": "pending",
    }
    if session is None:
        return view
    view |= {"started_at": session["started_at"], "expires_at": session["expires_at"]}
    location = session["location"]
    if location is None:
        return view | {"state": "awaiting_fix"}

    age = (now - location["captured_at"]).total_seconds()
    live = age <= settings.location_stale_seconds
    view |= {
        "state": "live" if live else "stale",
        "location": location
        | {"low_accuracy": location["accuracy_m"] > settings.low_accuracy_meters},
        "straight_line_m": haversine_m(
            Coordinates(location["lat"], location["lng"]),
            Coordinates(hospital["lat"], hospital["lng"]),
        ),
    }
    if session["routing_failed"]:
        view["routing_status"] = "unavailable"
    route = session["route"]
    # A stale position or an old route must not be presented as a current ETA.
    if route and live:
        route_age = (now - route["computed_at"]).total_seconds()
        if route_age <= settings.route_max_age_seconds:
            view["route"] = {
                "distance_m": route["distance_m"],
                "eta_at": route["computed_at"] + timedelta(seconds=route["duration_s"]),
                "computed_at": route["computed_at"],
                "path": route["path"],
            }
            if not session["routing_failed"]:
                view["routing_status"] = "ok"
    return view


def assessment_for(appointment: dict, tracking: dict, now: datetime, rules: Rules) -> Assessment:
    route = tracking["route"]
    return assess(
        PatientSignal(
            scheduled_at=appointment["scheduled_at"],
            status=AppointmentStatus(appointment["status"]),
            location_is_live=tracking["state"] == "live",
            distance_to_hospital_m=tracking["straight_line_m"],
            arrival_at=route["eta_at"] if route else None,
        ),
        now,
        rules,
    )
