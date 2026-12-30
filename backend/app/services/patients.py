"""Adding a patient and their appointment from a dashboard.

These patients get no password: they reach their visit through a location request link.
"""

import logging
from collections.abc import Callable
from datetime import datetime, timedelta
from uuid import uuid4

from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import DUMMY_HASH
from app.demo_places import PLACES
from app.domain.appointments import AppointmentStatus
from app.domain.phone import normalize_phone
from app.repositories.repositories import AppointmentRepository, UserRepository

logger = logging.getLogger(__name__)

EARLIEST = timedelta(minutes=-30)
LATEST = timedelta(days=60)


class PatientService:
    def __init__(
        self,
        users: UserRepository,
        appointments: AppointmentRepository,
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
        try:
            number = normalize_phone(phone)
        except ValueError as error:
            raise AppError(422, "invalid_phone", str(error)) from None
        if doctor_id not in [d["_id"] for d in await self._doctors(viewer)]:
            raise AppError(422, "invalid_doctor", "Choose a doctor from the list.")
        if not now + EARLIEST <= scheduled_at <= now + LATEST:
            raise AppError(
                422, "invalid_time", "Choose an appointment time from now up to 60 days ahead."
            )
        origin = None
        if demo_area and self._settings.demo_mode:
            if demo_area not in PLACES:
                raise AppError(422, "invalid_area", "Choose an area from the list.")
            origin = dict(zip(("lat", "lng"), PLACES[demo_area], strict=True))

        # The same person coming back; relatives may share a number, so the name counts too.
        known = await self._users.patients_by_phone(number)
        match = next((p for p in known if p["name"].casefold() == name.casefold()), None)
        patient_id = match["_id"] if match else f"user-{uuid4().hex}"
        if not match:
            await self._users.create(
                {
                    "_id": patient_id,
                    "username": patient_id,
                    "name": name,
                    "role": "patient",
                    "phone": number,
                    "password_hash": DUMMY_HASH,  # of a random value: cannot sign in
                    "link_only": True,
                }
            )
        appointment_id = f"appt-{uuid4().hex}"
        await self._appointments.create(
            {
                "_id": appointment_id,
                "patient_id": patient_id,
                "doctor_id": doctor_id,
                "hospital_id": viewer["hospital_id"],
                "scheduled_at": scheduled_at.replace(second=0, microsecond=0),
                "reason": reason.strip() or "Consultation",
                "status": AppointmentStatus.SCHEDULED.value,
                "demo_origin": origin,
                "created_at": now,
            }
        )
        logger.info("Appointment %s added", appointment_id)
        return appointment_id

    async def _doctors(self, viewer: dict) -> list[dict]:
        """Doctors book for themselves, staff for any doctor at their hospital."""
        if viewer["role"] == "doctor":
            return [{"_id": viewer["_id"], "name": viewer["name"]}]
        return await self._users.doctors(viewer["hospital_id"])
