from datetime import datetime
from uuid import uuid4

from pymongo import ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase


class TrackingRepository:
    """A session document exists only while sharing is active. Only the latest
    position is kept (no trail), and it is erased when the session ends."""

    def __init__(self, db: AsyncDatabase):
        self._sessions = db.tracking_sessions
        self._consents = db.consent_events

    async def start(
        self, appointment_id: str, patient_id: str, now: datetime, expires_at: datetime
    ) -> dict:
        session = {
            "_id": uuid4().hex,
            "appointment_id": appointment_id,
            "patient_id": patient_id,
            "started_at": now,
            "expires_at": expires_at,
            "location": None,
            "route": None,
            "routing_failed": False,
            "reached_at": None,
        }
        await self._sessions.delete_one({"appointment_id": appointment_id})
        await self._sessions.insert_one(session)
        return session

    async def active(self, appointment_ids: list[str], now: datetime) -> dict[str, dict]:
        query = {"appointment_id": {"$in": appointment_ids}, "expires_at": {"$gt": now}}
        return {s["appointment_id"]: s async for s in self._sessions.find(query)}

    async def set_location(self, appointment_id: str, now: datetime, location: dict) -> dict | None:
        return await self._sessions.find_one_and_update(
            {"appointment_id": appointment_id, "expires_at": {"$gt": now}},
            {"$set": {"location": location}},
            return_document=ReturnDocument.AFTER,
        )

    async def set_route(self, session_id: str, route: dict | None) -> dict | None:
        """Matches on the session id: a route that arrives after sharing stopped is dropped.
        On failure (route=None) the last good route is kept and the failure flagged."""
        update = {"routing_failed": route is None}
        if route is not None:
            update["route"] = route
        return await self._sessions.find_one_and_update(
            {"_id": session_id}, {"$set": update}, return_document=ReturnDocument.AFTER
        )

    async def set_reached(self, session_id: str, at: datetime | None) -> dict | None:
        """When the patient got to the hospital: a time only, erased with the session."""
        return await self._sessions.find_one_and_update(
            {"_id": session_id}, {"$set": {"reached_at": at}}, return_document=ReturnDocument.AFTER
        )

    async def forget_routes(self, appointment_ids: list[str]) -> None:
        """The destination moved: distances to the old one must not be shown."""
        await self._sessions.update_many(
            {"appointment_id": {"$in": appointment_ids}},
            {"$set": {"route": None, "routing_failed": False, "reached_at": None}},
        )

    async def end(self, appointment_id: str) -> bool:
        result = await self._sessions.delete_one({"appointment_id": appointment_id})
        return result.deleted_count > 0

    async def log_consent(
        self, patient_id: str, appointment_id: str, action: str, now: datetime
    ) -> None:
        """Audit trail of consent decisions. Deliberately holds no coordinates."""
        await self._consents.insert_one(
            {
                "patient_id": patient_id,
                "appointment_id": appointment_id,
                "action": action,
                "at": now,
            }
        )
