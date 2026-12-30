"""What doctors and staff do to a visit: move it along, take that back, or delete it."""

import logging
from collections.abc import Callable
from datetime import datetime

from app.core.errors import AppError
from app.domain.appointments import AppointmentStatus, recorded_times, transitions_for
from app.repositories.repositories import (
    AppointmentRepository,
    InviteRepository,
    TrackingRepository,
    UserRepository,
)
from app.services.access import reachable_appointment, viewer_scope
from app.services.sharing import end_sharing

logger = logging.getLogger(__name__)


class VisitService:
    def __init__(
        self,
        users: UserRepository,
        appointments: AppointmentRepository,
        tracking: TrackingRepository,
        invites: InviteRepository,
        clock: Callable[[], datetime],
    ):
        self._users = users
        self._appointments = appointments
        self._tracking = tracking
        self._invites = invites
        self._clock = clock

    async def change_status(
        self, viewer: dict, appointment_id: str, new: AppointmentStatus
    ) -> None:
        appointment = await reachable_appointment(self._appointments, viewer, appointment_id)
        current = AppointmentStatus(appointment["status"])
        if new == current:
            raise AppError(409, "conflict", f"This appointment is already {_words(new)}.")
        if new not in transitions_for(viewer["role"], current):
            raise AppError(
                409,
                "invalid_transition",
                f"An appointment that is {_words(current)} cannot become {_words(new)}.",
            )
        now = self._clock()
        # A no-show marked by mistake keeps the arrival recorded before it.
        arrived_at = appointment.get("arrived_at") or await self._reached_at(appointment_id, now)
        times = recorded_times(current, new, now, arrived_at)
        if not await self._appointments.change_status(appointment_id, current, new, times):
            raise _conflict()
        # Once the patient is here, or the visit is over, there is no reason to track them. Going
        # back to scheduled must not revive sharing left over from an interrupted change.
        await self._end_sharing(appointment)
        logger.info("Appointment %s: %s -> %s", appointment_id, current, new)

    async def reopen(self, viewer: dict, appointment_id: str) -> None:
        """OPD not completed after all: back to the status it had before."""
        appointment = await reachable_appointment(self._appointments, viewer, appointment_id)
        if appointment["status"] != AppointmentStatus.COMPLETED:
            raise AppError(409, "not_completed", "This OPD visit is not marked as completed.")
        # Sharing left over from an interrupted change must not come back without consent.
        await self._end_sharing(appointment)
        previous = appointment.get("completed_from") or AppointmentStatus.CHECKED_IN
        if not await self._appointments.change_status(
            appointment_id,
            AppointmentStatus.COMPLETED,
            previous,
            {"completed_at": None, "completed_from": None},
        ):
            raise _conflict()
        logger.info("Appointment %s: reopened as %s", appointment_id, previous)

    async def delete(self, viewer: dict, appointment_ids: list[str]) -> None:
        """Erases appointments, and the patients left with none. The consent log, which
        holds no names or positions, is kept."""
        for appointment_id in appointment_ids:
            deleted = await self._appointments.delete(*viewer_scope(viewer), appointment_id)
            if not deleted:
                continue  # already deleted by someone else, or not theirs
            patient_id = deleted["patient_id"]
            await self._invites.delete(appointment_id)
            await end_sharing(
                self._tracking, patient_id, appointment_id, "ended_by_delete", self._clock()
            )
            if not await self._appointments.patient_has_any(patient_id):
                await self._users.delete_patient(patient_id)
            logger.info("Appointment %s deleted by %s", appointment_id, viewer["_id"])

    async def _reached_at(self, appointment_id: str, now: datetime) -> datetime | None:
        """When the patient's phone reached the hospital, if they are sharing."""
        session = (await self._tracking.active([appointment_id], now)).get(appointment_id)
        return session.get("reached_at") if session else None

    async def _end_sharing(self, appointment: dict) -> None:
        await end_sharing(
            self._tracking,
            appointment["patient_id"],
            appointment["_id"],
            "ended_by_visit",
            self._clock(),
        )


def _words(status: AppointmentStatus) -> str:
    return status.replace("_", " ")


def _conflict() -> AppError:
    return AppError(409, "conflict", "This appointment just changed. Refresh and retry.")
