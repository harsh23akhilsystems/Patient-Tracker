"""The live dashboard for doctors and staff."""

from collections.abc import Callable
from dataclasses import asdict
from datetime import datetime, timedelta

from app.core.config import Settings
from app.core.errors import not_found
from app.domain.appointments import AppointmentStatus, in_hospital, transitions_for
from app.domain.intelligence import Assessment, QueueEntry, advise_queue
from app.services.access import viewer_scope
from app.services.ports import (
    AppointmentStore,
    HospitalStore,
    InviteStore,
    TrackingStore,
    UserStore,
)
from app.services.presenter import assessment_for, rules_from, tracking_view
from app.services.queue import queue_views
from app.services.tracking import WINDOW_AFTER, WINDOW_BEFORE

# Visits that have left the screen still count in the numbers of the same session.
NUMBERS_LOOK_BACK = timedelta(hours=24)

CLOSED = (AppointmentStatus.COMPLETED, AppointmentStatus.NO_SHOW)


class DashboardService:
    def __init__(
        self,
        users: UserStore,
        appointments: AppointmentStore,
        hospitals: HospitalStore,
        tracking: TrackingStore,
        invites: InviteStore,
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
            "arrival_radius_m": self._settings.arrival_radius_meters,
            # Advice orders one doctor's queue, so it means nothing across several.
            "advice": asdict(advise_queue(_entries(shown, names, assessments, queue), now, rules))
            if viewer["role"] == "doctor"
            else None,
            "appointments": [
                self._row(a, viewer["role"], names, phones)
                | {
                    "invite": invites.get(a["_id"]),
                    "tracking": tracking[a["_id"]],
                    "in_hospital": in_hospital(
                        AppointmentStatus(a["status"]),
                        tracking[a["_id"]]["straight_line_m"],
                        self._settings.arrival_radius_meters,
                    ),
                    "assessment": asdict(assessments[a["_id"]])
                    if a["_id"] in assessments
                    else None,
                    "queue": queue[a["_id"]],
                }
                for a in shown
            ],
        }

    @staticmethod
    def _row(appointment: dict, role: str, names: dict[str, str], phones: dict[str, str]) -> dict:
        """What is known about the visit itself, apart from the journey."""
        status = AppointmentStatus(appointment["status"])
        return {
            "id": appointment["_id"],
            "patient_name": names.get(appointment["patient_id"], "Unknown patient"),
            "phone": phones.get(appointment["patient_id"]),
            "doctor_name": names.get(appointment["doctor_id"], "Unknown doctor"),
            "scheduled_at": appointment["scheduled_at"],
            "status": status,
            "completed_at": appointment.get("completed_at"),
            "reason": appointment["reason"],
            "allowed_statuses": sorted(transitions_for(role, status)),
        }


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
