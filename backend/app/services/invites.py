"""Asking a patient to share: their mobile number and a private link to their visit.

The API creates the link; staff send it from their own WhatsApp or SMS app. The link
opens one appointment only, and nothing is tracked until the patient presses Allow.
"""

import hashlib
import logging
import secrets
from collections.abc import Callable
from datetime import datetime, timedelta

from app.core.errors import AppError
from app.domain.appointments import AppointmentStatus
from app.domain.phone import normalize_phone
from app.repositories.repositories import (
    AppointmentRepository,
    InviteRepository,
    TrackingRepository,
    UserRepository,
)
from app.services.access import reachable_appointment

logger = logging.getLogger(__name__)

# Past the appointment time, so that a late patient can still use the link.
VALID_AFTER_APPOINTMENT = timedelta(hours=4)


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class InviteService:
    def __init__(
        self,
        users: UserRepository,
        appointments: AppointmentRepository,
        invites: InviteRepository,
        tracking: TrackingRepository,
        clock: Callable[[], datetime],
    ):
        self._users = users
        self._appointments = appointments
        self._invites = invites
        self._tracking = tracking
        self._clock = clock

    async def set_phone(self, viewer: dict, appointment_id: str, phone: str) -> None:
        appointment = await reachable_appointment(self._appointments, viewer, appointment_id)
        try:
            number = normalize_phone(phone)
        except ValueError as error:
            raise AppError(422, "invalid_phone", str(error)) from None
        patient = await self._users.by_id(appointment["patient_id"])
        if patient and patient.get("phone") not in (None, number):
            # The old link may be on a stranger's phone, and it shows where the patient is.
            await self._invites.delete_for_patient(appointment["patient_id"])
        await self._users.set_phone(appointment["patient_id"], number)

    async def create(self, viewer: dict, appointment_id: str) -> dict:
        """Returns the link's token once; only its hash is stored. Replaces any older link."""
        appointment = await reachable_appointment(self._appointments, viewer, appointment_id)
        if appointment["status"] != AppointmentStatus.SCHEDULED:
            raise AppError(
                409, "appointment_closed", "Location sharing is not needed for this appointment."
            )
        patient = await self._users.by_id(appointment["patient_id"])
        if not patient or not patient.get("phone"):
            raise AppError(409, "phone_missing", "Add the patient's mobile number first.")
        now = self._clock()
        token = secrets.token_urlsafe(24)
        expires_at = max(appointment["scheduled_at"], now) + VALID_AFTER_APPOINTMENT
        await self._invites.replace(
            _digest(token), appointment_id, appointment["patient_id"], now, expires_at
        )
        logger.info("Location request created for appointment %s", appointment_id)
        return {"token": token, "phone": patient["phone"], "expires_at": expires_at}

    async def resolve(self, token: str) -> dict:
        invite = await self._invites.active(_digest(token), self._clock())
        if not invite:
            raise AppError(
                410, "link_expired", "This link has expired. Ask the hospital for a new one."
            )
        return invite

    async def decline(self, invite: dict) -> None:
        await self._invites.set_declined(invite["_id"], True)
        await self._tracking.log_consent(
            invite["patient_id"], invite["appointment_id"], "declined", self._clock()
        )

    async def accepted(self, invite: dict) -> None:
        await self._invites.set_declined(invite["_id"], False)
