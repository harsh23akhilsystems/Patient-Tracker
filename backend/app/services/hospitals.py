"""The hospital's own details. Its position is where every distance is measured to."""

import logging

from app.core.errors import not_found
from app.services.ports import AppointmentStore, HospitalStore, TrackingStore

logger = logging.getLogger(__name__)


class HospitalService:
    def __init__(
        self, hospitals: HospitalStore, appointments: AppointmentStore, tracking: TrackingStore
    ):
        self._hospitals = hospitals
        self._appointments = appointments
        self._tracking = tracking

    async def update(self, staff: dict, details: dict) -> None:
        if not await self._hospitals.update(staff["hospital_id"], details):
            raise not_found("Hospital")
        ids = await self._appointments.ids_for_hospital(staff["hospital_id"])
        await self._tracking.forget_routes(ids)
        logger.info("Hospital %s location changed", staff["hospital_id"])
