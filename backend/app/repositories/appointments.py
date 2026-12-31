from datetime import datetime

from pymongo.asynchronous.database import AsyncDatabase


class AppointmentRepository:
    def __init__(self, db: AsyncDatabase):
        self._col = db.appointments

    async def for_owner(
        self, field: str, owner_id: str, start: datetime, end: datetime
    ) -> list[dict]:
        query = {field: owner_id, "scheduled_at": {"$gte": start, "$lte": end}}
        return await self._col.find(query).sort("scheduled_at", 1).to_list()

    async def patients_to_simulate(self, start: datetime, end: datetime) -> list[str]:
        """Patients with an open visit and a simulated start point."""
        query = {
            "status": "scheduled",
            "demo_origin": {"$ne": None},
            "scheduled_at": {"$gte": start, "$lte": end},
        }
        return await self._col.distinct("patient_id", query)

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
