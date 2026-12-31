"""Adding a patient and their appointment from a dashboard.

These patients get no password: they reach their visit through a location request link.
"""

import logging
from collections.abc import Callable
from datetime import datetime, timedelta

from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import DUMMY_HASH
from app.demo.places import PLACES
from app.services.ports import AppointmentStore, UserStore
from app.services.records import checked_phone, new_appointment, new_id

logger = logging.getLogger(__name__)

EARLIEST = timedelta(minutes=-30)
LATEST = timedelta(days=60)


class PatientService:
    def __init__(
        self,
        users: UserStore,
        appointments: AppointmentStore,
        settings: Settings,
        clock: Callable[[], datetime],
    ):
        self._users = users
        self._appointments = appointments
        self._settings = settings
        self._clock = clock

    async def options(self, viewer: dict) -> dict:
        return {
            "doctors": await self._doctors(viewer),
            "demo_areas": list(PLACES) if self._settings.demo_mode else [],
        }

    async def add(
        self,
        viewer: dict,
        name: str,
        phone: str,
        doctor_id: str,
        scheduled_at: datetime,
        reason: str,
        demo_area: str | None,
    ) -> str:
        """Returns the new appointment's id."""
        name, now = " ".join(name.split()), self._clock()
        if not name:
            raise AppError(422, "invalid_name", "Enter the patient's name.")
        number = checked_phone(phone)
        if doctor_id not in [d["_id"] for d in await self._doctors(viewer)]:
            raise AppError(422, "invalid_doctor", "Choose a doctor from the list.")
        if not now + EARLIEST <= scheduled_at <= now + LATEST:
            raise AppError(
                422, "invalid_time", "Choose an appointment time from now up to 60 days ahead."
            )
        origin = self._start_point(demo_area)

        appointment = new_appointment(
            patient_id=await self._known_or_new(name, number),
            doctor_id=doctor_id,
            hospital_id=viewer["hospital_id"],
            scheduled_at=scheduled_at,
            reason=reason.strip() or "Consultation",
            origin=origin,
            now=now,
        )
        await self._appointments.create(appointment)
        logger.info("Appointment %s added", appointment["_id"])
        return appointment["_id"]

    def _start_point(self, demo_area: str | None) -> tuple[float, float] | None:
        if not demo_area or not self._settings.demo_mode:
            return None
        if demo_area not in PLACES:
            raise AppError(422, "invalid_area", "Choose an area from the list.")
        return PLACES[demo_area]

    async def _known_or_new(self, name: str, phone: str) -> str:
        """The id of the same person coming back, or of a new patient. Relatives may share a
        number, so the name counts too."""
        for person in await self._users.patients_by_phone(phone):
            if person["name"].casefold() == name.casefold():
                return person["_id"]
        patient_id = new_id("user")
        await self._users.create(
            {
                "_id": patient_id,
                "username": patient_id,
                "name": name,
                "role": "patient",
                "phone": phone,
                "password_hash": DUMMY_HASH,  # of a random value: cannot sign in
                "link_only": True,
            }
        )
        return patient_id

    async def _doctors(self, viewer: dict) -> list[dict]:
        """Doctors book for themselves, staff for any doctor at their hospital."""
        if viewer["role"] == "doctor":
            return [{"_id": viewer["_id"], "name": viewer["name"]}]
        return await self._users.doctors(viewer["hospital_id"])
