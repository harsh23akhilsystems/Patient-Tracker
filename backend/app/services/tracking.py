"""Patient-side use cases: consent, location updates and stopping."""

import logging
from collections.abc import Callable
from datetime import datetime, timedelta

from app.core.config import Settings
from app.core.errors import AppError, not_found
from app.domain.appointments import AppointmentStatus
from app.domain.geo import Coordinates, haversine_m
from app.repositories.repositories import (
    AppointmentRepository,
    HospitalRepository,
    TrackingRepository,
    UserRepository,
)
from app.services.presenter import assessment_for, rules_from, tracking_view
from app.services.routing import RoutingProvider, RoutingUnavailable
from app.services.sharing import end_sharing

logger = logging.getLogger(__name__)

# Appointments shown around "now". A rolling window avoids midnight/timezone edges.
WINDOW_BEFORE = timedelta(hours=6)
WINDOW_AFTER = timedelta(hours=18)


class PatientTrackingService:
    def __init__(
        self,
        users: UserRepository,
        appointments: AppointmentRepository,
        hospitals: HospitalRepository,
        tracking: TrackingRepository,
        router: RoutingProvider,
        settings: Settings,
        clock: Callable[[], datetime],
    ):
        self._users = users
        self._appointments = appointments
        self._hospitals = hospitals
        self._tracking = tracking
        self._router = router
        self._settings = settings
        self._clock = clock

    async def list_appointments(self, patient_id: str) -> list[dict]:
        now = self._clock()
        found = await self._appointments.for_owner(
            "patient_id", patient_id, now - WINDOW_BEFORE, now + WINDOW_AFTER
        )
        sessions = await self._tracking.active([a["_id"] for a in found], now)
        return [await self._view(a, sessions.get(a["_id"])) for a in found]

    async def get(self, patient_id: str, appointment_id: str) -> dict:
        appointment = await self._owned(patient_id, appointment_id)
        sessions = await self._tracking.active([appointment_id], self._clock())
        return await self._view(appointment, sessions.get(appointment_id))

    async def start(self, patient_id: str, appointment_id: str) -> dict:
        appointment = await self._owned(patient_id, appointment_id)
        if appointment["status"] != AppointmentStatus.SCHEDULED:
            raise self._closed()
        now = self._clock()
        expires_at = now + timedelta(minutes=self._settings.tracking_max_minutes)
        await self._tracking.log_consent(patient_id, appointment_id, "granted", now)
        session = await self._tracking.start(appointment_id, patient_id, now, expires_at)
        # Staff may have closed the visit since it was read, before there was a session to end.
        current = await self._appointments.one_for_owner("patient_id", patient_id, appointment_id)
        if not current or current["status"] != AppointmentStatus.SCHEDULED:
            await self._end_for_closed_visit(patient_id, appointment_id)
            raise self._closed()
        logger.info("Tracking started for appointment %s", appointment_id)
        return await self._view(appointment, session)

    async def stop(self, patient_id: str, appointment_id: str) -> dict:
        appointment = await self._owned(patient_id, appointment_id)
        if await end_sharing(
            self._tracking, patient_id, appointment_id, "withdrawn", self._clock()
        ):
            logger.info("Tracking stopped for appointment %s", appointment_id)
        return await self._view(appointment, None)

    async def update_location(
        self,
        patient_id: str,
        appointment_id: str,
        position: Coordinates,
        accuracy_m: float,
        fix_age_s: float,
        source: str,
    ) -> dict:
        if source == "simulated" and not self._settings.demo_mode:
            raise AppError(403, "simulation_disabled", "Simulated locations are turned off.")
        appointment = await self._owned(patient_id, appointment_id)
        if appointment["status"] != AppointmentStatus.SCHEDULED:
            await self._end_for_closed_visit(patient_id, appointment_id)
            raise self._ended()
        now = self._clock()
        session = await self._tracking.set_location(
            appointment_id,
            now,
            {
                "lat": position.lat,
                "lng": position.lng,
                "accuracy_m": accuracy_m,
                "source": source,
                # The device sends the age of the fix rather than a timestamp, so
                # a wrong phone clock cannot make old positions look fresh.
                "captured_at": now - timedelta(seconds=fix_age_s),
            },
        )
        if session is None:
            raise self._ended()
        hospital = await self._hospital(appointment)
        session = await self._note_arrival(session, position, hospital, now)
        if self._needs_route(session, position, now):
            route = await self._compute_route(position, hospital)
            session = await self._tracking.set_route(session["_id"], route)
        return await self._view(appointment, session)

    async def _note_arrival(
        self, session: dict, position: Coordinates, hospital: dict, now: datetime
    ) -> dict:
        """Records when the patient reached the hospital, or that they left it again."""
        away_m = haversine_m(position, Coordinates(hospital["lat"], hospital["lng"]))
        radius_m = self._settings.arrival_radius_meters
        reached = bool(session.get("reached_at"))
        # Leaving takes twice the distance, so that GPS drift does not restart the arrival time.
        changed = away_m > 2 * radius_m if reached else away_m <= radius_m
        if not changed:
            return session
        updated = await self._tracking.set_reached(session["_id"], None if reached else now)
        if updated is None:
            raise self._ended()
        return updated

    async def _end_for_closed_visit(self, patient_id: str, appointment_id: str) -> None:
        await end_sharing(
            self._tracking, patient_id, appointment_id, "ended_by_visit", self._clock()
        )

    @staticmethod
    def _closed() -> AppError:
        return AppError(
            409, "appointment_closed", "Location sharing is not needed for this appointment."
        )

    @staticmethod
    def _ended() -> AppError:
        return AppError(
            409, "tracking_inactive", "Location sharing has ended. Start it again to continue."
        )

    def _needs_route(self, session: dict, position: Coordinates, now: datetime) -> bool:
        """Recompute only after real movement or enough time: OSRM is a shared resource."""
        route = session["route"]
        if route is None or session["routing_failed"]:
            return True
        moved = haversine_m(Coordinates(*route["origin"]), position)
        age = (now - route["computed_at"]).total_seconds()
        return (
            moved >= self._settings.route_refresh_meters
            or age >= self._settings.route_refresh_seconds
        )

    async def _compute_route(self, position: Coordinates, hospital: dict) -> dict | None:
        try:
            route = await self._router.route(
                position, Coordinates(hospital["lat"], hospital["lng"])
            )
        except RoutingUnavailable:
            return None
        return {
            "origin": [position.lat, position.lng],
            "distance_m": route.distance_m,
            "duration_s": route.duration_s,
            "path": route.path,
            "computed_at": self._clock(),
        }

    async def _owned(self, patient_id: str, appointment_id: str) -> dict:
        found = await self._appointments.one_for_owner("patient_id", patient_id, appointment_id)
        if not found:
            raise not_found("Appointment")
        return found

    async def _hospital(self, appointment: dict) -> dict:
        hospital = await self._hospitals.by_id(appointment["hospital_id"])
        if not hospital:
            raise not_found("Hospital")
        return hospital

    async def _view(self, appointment: dict, session: dict | None) -> dict:
        now = self._clock()
        hospital = await self._hospital(appointment)
        tracking = tracking_view(session, hospital, now, self._settings)
        assessment = assessment_for(appointment, tracking, now, rules_from(self._settings))
        names = await self._users.names([appointment["doctor_id"]])
        return {
            "id": appointment["_id"],
            "scheduled_at": appointment["scheduled_at"],
            "status": appointment["status"],
            "reason": appointment["reason"],
            "doctor_name": names.get(appointment["doctor_id"], "Your doctor"),
            "hospital": hospital,
            "tracking": tracking,
            "classification": assessment.classification,
            "minutes_late": assessment.minutes_late,
            "demo_origin": appointment.get("demo_origin") if self._settings.demo_mode else None,
        }
