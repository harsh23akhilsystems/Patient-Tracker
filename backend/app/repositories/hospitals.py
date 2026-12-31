from pymongo.asynchronous.database import AsyncDatabase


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
