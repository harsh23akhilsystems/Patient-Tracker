"""The live dashboard for doctors and staff."""

import logging
from collections.abc import Callable
from dataclasses import asdict
from datetime import datetime, timedelta

from app.core.config import Settings
from app.core.errors import not_found
from app.domain.appointments import AppointmentStatus, transitions_for
from app.domain.intelligence import Assessment, QueueEntry, advise_queue
from app.repositories.repositories import (
    AppointmentRepository,
    HospitalRepository,
    InviteRepository,
    TrackingRepository,
    UserRepository,
)
from app.services.access import viewer_scope
from app.services.presenter import assessment_for, rules_from, tracking_view
from app.services.queue import queue_views
from app.services.tracking import WINDOW_AFTER, WINDOW_BEFORE

logger = logging.getLogger(__name__)

# Visits that have left the screen still count in the numbers of the same session.
NUMBERS_LOOK_BACK = timedelta(hours=24)

CLOSED = (AppointmentStatus.COMPLETED, AppointmentStatus.NO_SHOW)


class DashboardService:
    def __init__(
        self,
        users: UserRepository,
        appointments: AppointmentRepository,
        hospitals: HospitalRepository,
        tracking: TrackingRepository,
        invites: InviteRepository,
        settings: Settings,
        clock: Callable[[], datetime],
    ):
        self._users = users
        self._appointments = appointments
        self._hospitals = hospitals
        self._tracking = tracking
        self._invites = invites
        self._settings = settings
        self._clock = clock

    async def dashboard(self, viewer: dict) -> dict:
        now = self._clock()
        rules = rules_from(self._settings)
        hospital = await self._hospitals.by_id(viewer["hospital_id"])
        if not hospital:
            raise not_found("Hospital")
        numbered = await self._appointments.for_owner(
            *viewer_scope(viewer), now - NUMBERS_LOOK_BACK, now + WINDOW_AFTER
        )
        shown = [a for a in numbered if a["scheduled_at"] >= now - WINDOW_BEFORE]
        ids = [a["_id"] for a in shown]
        patient_ids = [a["patient_id"] for a in shown]
        sessions = await self._tracking.active(ids, now)
        invites = await self._invites.for_appointments(ids, now)
        names = await self._users.names(patient_ids + [a["doctor_id"] for a in shown])
        phones = await self._users.phones(patient_ids)

        tracking = {i: tracking_view(sessions.get(i), hospital, now, self._settings) for i in ids}
        assessments = {
            a["_id"]: assessment_for(a, tracking[a["_id"]], now, rules)
            for a in shown
            if a["status"] not in CLOSED
        }
        queue = queue_views(numbered, sessions, assessments, now, self._settings)
        return {
            "generated_at": now,
            "public_url": self._settings.public_url(),
            "hospital": hospital,
            # Advice orders one doctor's queue, so it means nothing across several.
            "advice": asdict(advise_queue(_entries(shown, names, assessments, queue), now, rules))
            if viewer["role"] == "doctor"
            else None,
            "appointments": [
                {
                    "id": a["_id"],
                    "patient_name": names.get(a["patient_id"], "Unknown patient"),
                    "phone": phones.get(a["patient_id"]),
                    "invite": invites.get(a["_id"]),
                    "doctor_name": names.get(a["doctor_id"], "Unknown doctor"),
                    "scheduled_at": a["scheduled_at"],
                    "status": a["status"],
                    "completed_at": a.get("completed_at"),
                    "reason": a["reason"],
                    "allowed_statuses": sorted(
                        transitions_for(viewer["role"], AppointmentStatus(a["status"]))
                    ),
                    "tracking": tracking[a["_id"]],
                    "assessment": asdict(assessments[a["_id"]])
                    if a["_id"] in assessments
                    else None,
                    "queue": queue[a["_id"]],
                }
                for a in shown
            ],
        }

    async def set_hospital(self, staff: dict, details: dict) -> None:
        if not await self._hospitals.update(staff["hospital_id"], details):
            raise not_found("Hospital")
        ids = await self._appointments.ids_for_hospital(staff["hospital_id"])
        await self._tracking.forget_routes(ids)
        logger.info("Hospital %s location changed", staff["hospital_id"])


def _entries(
    shown: list[dict],
    names: dict[str, str],
    assessments: dict[str, Assessment],
    queue: dict[str, dict],
) -> list[QueueEntry]:
    """The open visits in the planned order, for the suggestion."""
    planned = {appointment_id: i for i, appointment_id in enumerate(queue)}
    return [
        QueueEntry(
            a["_id"],
            names.get(a["patient_id"], "Unknown patient"),
            a["scheduled_at"],
            AppointmentStatus(a["status"]),
            assessments[a["_id"]],
        )
        for a in sorted(shown, key=lambda a: planned[a["_id"]])
        if a["_id"] in assessments
    ]
