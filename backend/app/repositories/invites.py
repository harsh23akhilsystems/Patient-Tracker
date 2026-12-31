from datetime import datetime

from pymongo.asynchronous.database import AsyncDatabase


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
