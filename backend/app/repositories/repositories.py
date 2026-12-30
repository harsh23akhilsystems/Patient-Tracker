"""All MongoDB access lives here; services never build queries."""

from datetime import datetime
from uuid import uuid4

from pymongo import ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase


class UserRepository:
    def __init__(self, db: AsyncDatabase):
        self._col = db.users

    async def by_id(self, user_id: str) -> dict | None:
        return await self._col.find_one({"_id": user_id})

    async def by_username(self, username: str) -> dict | None:
        return await self._col.find_one({"username": username})

    async def names(self, ids: list[str]) -> dict[str, str]:
        cursor = self._col.find({"_id": {"$in": ids}}, {"name": 1})
        return {u["_id"]: u["name"] async for u in cursor}

    async def phones(self, ids: list[str]) -> dict[str, str]:
        cursor = self._col.find({"_id": {"$in": ids}, "phone": {"$ne": None}}, {"phone": 1})
        return {u["_id"]: u["phone"] async for u in cursor}

    async def delete_patient(self, user_id: str) -> None:
        await self._col.delete_one({"_id": user_id, "role": "patient"})

    async def patients_by_phone(self, phone: str) -> list[dict]:
        return await self._col.find({"role": "patient", "phone": phone}).to_list()

    async def doctors(self, hospital_id: str) -> list[dict]:
        query = {"role": "doctor", "hospital_id": hospital_id}
        return await self._col.find(query, {"name": 1}).sort("name", 1).to_list()

    async def create(self, user: dict) -> None:
        await self._col.insert_one(user)

    async def set_phone(self, user_id: str, phone: str) -> None:
        await self._col.update_one({"_id": user_id}, {"$set": {"phone": phone}})


class HospitalRepository:
    def __init__(self, db: AsyncDatabase):
        self._col = db.hospitals

    async def by_id(self, hospital_id: str) -> dict | None:
        return await self._col.find_one({"_id": hospital_id})

    async def update(self, hospital_id: str, details: dict) -> bool:
        """No longer demo data, so that seeding keeps the real address."""
        result = await self._col.update_one(
            {"_id": hospital_id}, {"$set": details | {"demo": False}}
        )
        return result.matched_count == 1


class AppointmentRepository:
    def __init__(self, db: AsyncDatabase):
        self._col = db.appointments

    async def for_owner(
        self, field: str, owner_id: str, start: datetime, end: datetime
    ) -> list[dict]:
        query = {field: owner_id, "scheduled_at": {"$gte": start, "$lte": end}}
        return await self._col.find(query).sort("scheduled_at", 1).to_list()

    async def create(self, appointment: dict) -> None:
        await self._col.insert_one(appointment)

    async def delete(self, field: str, owner_id: str, appointment_id: str) -> dict | None:
        """Returns what was deleted, or None if it is gone or belongs to someone else."""
        return await self._col.find_one_and_delete({"_id": appointment_id, field: owner_id})

    async def patient_has_any(self, patient_id: str) -> bool:
        return await self._col.find_one({"patient_id": patient_id}, {"_id": 1}) is not None

    async def ids_for_hospital(self, hospital_id: str) -> list[str]:
        return await self._col.distinct("_id", {"hospital_id": hospital_id})

    async def one_for_owner(self, field: str, owner_id: str, appointment_id: str) -> dict | None:
        """Ownership is part of the query, so another user's id looks like a missing one."""
        return await self._col.find_one({"_id": appointment_id, field: owner_id})

    async def change_status(
        self, appointment_id: str, current: str, new: str, details: dict | None = None
    ) -> bool:
        """Compare-and-set, so two simultaneous changes cannot both succeed."""
        result = await self._col.update_one(
            {"_id": appointment_id, "status": current}, {"$set": {"status": new} | (details or {})}
        )
        return result.matched_count == 1


class InviteRepository:
    """At most one location request per appointment. `_id` is a hash of the link's token."""

    def __init__(self, db: AsyncDatabase):
        self._col = db.tracking_invites

    async def replace(
        self,
        digest: str,
        appointment_id: str,
        patient_id: str,
        now: datetime,
        expires_at: datetime,
    ) -> None:
        await self._col.delete_one({"appointment_id": appointment_id})
        await self._col.insert_one(
            {
                "_id": digest,
                "appointment_id": appointment_id,
                "patient_id": patient_id,
                "created_at": now,
                "expires_at": expires_at,
                "declined": False,
            }
        )

    async def active(self, digest: str, now: datetime) -> dict | None:
        return await self._col.find_one({"_id": digest, "expires_at": {"$gt": now}})

    async def for_appointments(self, ids: list[str], now: datetime) -> dict[str, dict]:
        cursor = self._col.find({"appointment_id": {"$in": ids}, "expires_at": {"$gt": now}})
        return {i["appointment_id"]: i async for i in cursor}

    async def delete(self, appointment_id: str) -> None:
        await self._col.delete_one({"appointment_id": appointment_id})

    async def delete_for_patient(self, patient_id: str) -> None:
        await self._col.delete_many({"patient_id": patient_id})

    async def set_declined(self, digest: str, declined: bool) -> None:
        await self._col.update_one({"_id": digest}, {"$set": {"declined": declined}})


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
