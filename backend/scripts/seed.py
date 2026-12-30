"""Create indexes and (re)load demo data. Appointment times are relative to now.

Usage (from backend/): .venv/bin/python -m scripts.seed
"""

import asyncio
import sys
from datetime import UTC, datetime

from app.core.config import get_settings
from app.demo_data import DOCTORS, PATIENTS, STAFF, seed_demo_data
from app.repositories.database import create_client, ensure_indexes


async def main() -> None:
    settings = get_settings()
    if not settings.demo_mode or not settings.demo_password:
        sys.exit("Seeding needs DEMO_MODE=true and DEMO_PASSWORD in backend/.env.")
    client = create_client(settings.mongodb_uri)
    try:
        db = client[settings.mongodb_db]
        await ensure_indexes(db)
        counts = await seed_demo_data(
            db, datetime.now(UTC), settings.demo_password.get_secret_value()
        )
    finally:
        await client.close()
    print("Seeded:", ", ".join(f"{n} {name}" for name, n in counts.items()))
    skipped = len(DOCTORS) + len(STAFF) + len(PATIENTS) - counts["users"]
    if skipped:
        print(f"Left out {skipped} demo account(s): real accounts already use those usernames.")
    print("Doctors: ", ", ".join(u for u, _ in DOCTORS))
    print("Staff:   ", ", ".join(u for u, _ in STAFF))
    print("Patients:", ", ".join(p[0] for p in PATIENTS))
    print("Password: the DEMO_PASSWORD value in backend/.env")


if __name__ == "__main__":
    asyncio.run(main())
