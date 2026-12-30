from pymongo import ASCENDING, AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase


def create_client(uri: str) -> AsyncMongoClient:
    return AsyncMongoClient(uri, tz_aware=True, serverSelectionTimeoutMS=3000)


async def ensure_indexes(db: AsyncDatabase) -> None:
    await db.users.create_index("username", unique=True)
    await db.appointments.create_index([("doctor_id", ASCENDING), ("scheduled_at", ASCENDING)])
    await db.appointments.create_index([("hospital_id", ASCENDING), ("scheduled_at", ASCENDING)])
    await db.appointments.create_index([("patient_id", ASCENDING), ("scheduled_at", ASCENDING)])
    await db.tracking_sessions.create_index("appointment_id", unique=True)
    # MongoDB erases expired sessions, coordinates included, by itself. Reads
    # also filter on expires_at because the TTL monitor only runs each minute.
    await db.tracking_sessions.create_index("expires_at", expireAfterSeconds=0)
    await db.tracking_invites.create_index("appointment_id", unique=True)
    await db.tracking_invites.create_index("expires_at", expireAfterSeconds=0)
    await db.consent_events.create_index([("patient_id", ASCENDING), ("at", ASCENDING)])
