from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError

from app.core.errors import UsernameTaken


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
        try:
            await self._col.insert_one(user)
        except DuplicateKeyError:
            raise UsernameTaken(user["username"]) from None

    async def by_role(self, role: str) -> list[dict]:
        return await self._col.find({"role": role}).sort("username", 1).to_list()

    async def who_sign_in(self, ids: list[str] | None = None) -> list[dict]:
        """Everyone with a password, or those among `ids`. Link-only patients have none."""
        query: dict = {"link_only": {"$ne": True}}
        if ids is not None:
            query["_id"] = {"$in": ids}
        return await self._col.find(query).to_list()

    async def set_password_hash(self, username: str, password_hash: str) -> int:
        query = {"username": username, "link_only": {"$ne": True}}
        return await self._set_hash(query, password_hash)

    async def set_demo_password_hash(self, password_hash: str) -> int:
        return await self._set_hash({"demo": True}, password_hash)

    async def _set_hash(self, query: dict, password_hash: str) -> int:
        result = await self._col.update_many(query, {"$set": {"password_hash": password_hash}})
        return result.matched_count

    async def set_phone(self, user_id: str, phone: str) -> None:
        await self._col.update_one({"_id": user_id}, {"$set": {"phone": phone}})
