"""Accounts and bookings made from the command line by whoever runs the server."""

from collections.abc import Callable
from datetime import datetime

from app.core.security import hash_password, verify_password
from app.demo.data import HOSPITAL
from app.domain.phone import normalize_phone
from app.services.ports import AccountStore, AppointmentStore, HospitalStore
from app.services.records import new_appointment, new_id

ROLES = ("doctor", "staff", "patient")
MIN_PASSWORD = 8
MIN_NEW_PASSWORD = 12  # may protect a public address
MAX_PASSWORD = 200
PUBLISHED_PASSWORD = "demo-care-2026"  # printed in the README


class AccountService:
    """Refuses bad input with a ValueError whose text can be shown as it is."""

    def __init__(
        self,
        users: AccountStore,
        hospitals: HospitalStore,
        appointments: AppointmentStore,
        clock: Callable[[], datetime],
    ):
        self._users = users
        self._hospitals = hospitals
        self._appointments = appointments
        self._clock = clock

    async def doctors(self) -> list[dict]:
        return await self._users.by_role("doctor")

    async def is_taken(self, username: str) -> bool:
        return await self._users.by_username(_normal(username)) is not None

    async def add_user(
        self,
        role: str,
        username: str,
        name: str,
        password: str,
        *,
        hospital_id: str = HOSPITAL["_id"],
        phone: str | None = None,
    ) -> str:
        username, name = _normal(username), name.strip()
        if role not in ROLES:
            raise ValueError(f"Role must be one of: {', '.join(ROLES)}.")
        if not username or not name or len(username) > 80:
            raise ValueError("Username (up to 80 characters) and name are required.")
        if not MIN_PASSWORD <= len(password) <= MAX_PASSWORD:
            raise ValueError(f"Password must be {MIN_PASSWORD} to {MAX_PASSWORD} characters.")
        user = {
            "_id": new_id("user"),
            "username": username,
            "name": name,
            "role": role,
            "password_hash": hash_password(password),
        }
        if phone:
            user["phone"] = normalize_phone(phone)
        if role != "patient":
            if not await self._hospitals.by_id(hospital_id):
                raise ValueError(f"No hospital '{hospital_id}'. Run scripts/setup.sh first.")
            user["hospital_id"] = hospital_id
        await self._users.create(user)
        return user["_id"]

    async def add_appointment(
        self,
        patient: str,
        doctor: str,
        at: datetime,
        reason: str,
        origin: tuple[float, float] | None = None,
    ) -> str:
        patient_user = await self._person(patient, "patient")
        doctor_user = await self._person(doctor, "doctor")
        appointment = new_appointment(
            patient_id=patient_user["_id"],
            doctor_id=doctor_user["_id"],
            hospital_id=doctor_user["hospital_id"],
            scheduled_at=at,
            reason=reason,
            origin=origin,
            now=self._clock(),
        )
        await self._appointments.create(appointment)
        return appointment["_id"]

    async def set_password(self, username: str, password: str) -> int:
        """Returns how many accounts changed."""
        changed = await self._users.set_password_hash(_normal(username), _new_hash(password))
        if not changed:
            raise ValueError(f"No account '{_normal(username)}'.")
        return changed

    async def set_demo_password(self, password: str) -> int:
        changed = await self._users.set_demo_password_hash(_new_hash(password))
        if not changed:
            raise ValueError("No account 'demo'.")
        return changed

    async def easy_passwords(self) -> list[str]:
        """Accounts whose password is the published demo one or built from the username."""
        weak, published = [], {}
        for user in await self._users.who_sign_in():
            name, stored = user["username"], user["password_hash"]
            if stored not in published:  # the demo accounts share one hash, and checking is slow
                published[stored] = verify_password(PUBLISHED_PASSWORD, stored)
            if published[stored] or any(verify_password(name * n, stored) for n in (1, 2, 3)):
                weak.append(name)
        return weak

    async def _person(self, username: str, role: str) -> dict:
        user = await self._users.by_username(_normal(username))
        if not user or user["role"] != role:
            raise ValueError(f"No {role} with username '{_normal(username)}'.")
        return user


def _normal(username: str) -> str:
    return username.strip().lower()  # as signing in does


def _new_hash(password: str) -> str:
    if not MIN_NEW_PASSWORD <= len(password) <= MAX_PASSWORD:
        raise ValueError(f"Use {MIN_NEW_PASSWORD} to {MAX_PASSWORD} characters.")
    return hash_password(password)
