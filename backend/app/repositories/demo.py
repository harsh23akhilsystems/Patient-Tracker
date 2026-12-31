"""Loads the fictional records of `app.demo`. Records not flagged as demo are left alone."""

from datetime import datetime, timedelta
from uuid import uuid4

from app.demo.data import HOSPITAL, NOT_SHARING, build_demo_documents


async def seed_demo_data(db, now: datetime, password: str) -> dict[str, int]:
    """Replace demo records only; anything not flagged as demo is left alone.
    Mobile numbers and a hospital address entered by staff are kept. A demo person whose
    username a real account uses is left out. Old records go last, so an interrupted run
    loses nothing and can simply be repeated."""
    own = await db.hospitals.find_one({"_id": HOSPITAL["_id"], "demo": {"$ne": True}})
    documents = build_demo_documents(now, password, own or HOSPITAL)
    if own:
        del documents["hospitals"]
    wanted = [u["username"] for u in documents["users"]]
    real = db.users.find({"username": {"$in": wanted}, "demo": {"$ne": True}}, {"username": 1})
    taken = {f"demo-{u['username']}" async for u in real}
    documents["users"] = [u for u in documents["users"] if u["_id"] not in taken]
    documents["appointments"] = [
        a for a in documents["appointments"] if not {a["patient_id"], a["doctor_id"]} & taken
    ]
    known = db.users.find({"demo": True, "phone": {"$ne": None}}, {"phone": 1})
    phones = {u["_id"]: u["phone"] async for u in known}
    for user in documents["users"]:
        if user["_id"] in phones:
            user["phone"] = phones[user["_id"]]
    for name, docs in documents.items():
        for doc in docs:
            await db[name].replace_one({"_id": doc["_id"]}, doc, upsert=True)
        await db[name].delete_many({"demo": True, "_id": {"$nin": [d["_id"] for d in docs]}})
    # Removed ones too: their sessions would otherwise stay behind.
    old = {"appointment_id": {"$regex": "^demo-appt-"}}
    await db.tracking_sessions.delete_many(old)
    await db.tracking_invites.delete_many(old)
    await db.consent_events.delete_many(old)
    return {name: len(docs) for name, docs in documents.items()}


async def seed_demo_positions(db, now: datetime, minutes: int) -> int:
    """One invented position per travelling demo patient, labelled as simulated, so that the
    table has distances before anyone moves. Like any sharing, it ends after `minutes`."""
    travelling = {"demo": True, "status": "scheduled", "demo_origin": {"$ne": None}}
    skipped = [f"demo-{username}" for username in NOT_SHARING]
    sessions = [
        {
            "_id": uuid4().hex,
            "appointment_id": a["_id"],
            "patient_id": a["patient_id"],
            "started_at": now,
            "expires_at": now + timedelta(minutes=minutes),
            "location": a["demo_origin"]
            | {"accuracy_m": 10, "source": "simulated", "captured_at": now},
            "route": None,
            "routing_failed": False,
            "reached_at": None,
        }
        async for a in db.appointments.find(travelling | {"patient_id": {"$nin": skipped}})
    ]
    if sessions:
        await db.tracking_sessions.insert_many(sessions)
    return len(sessions)
