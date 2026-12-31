"""Create indexes and (re)load demo data. Appointment times are relative to now.

Usage (from backend/): .venv/bin/python -m scripts.seed [--without-positions]
Most travelling patients get one simulated position, unless --without-positions is given.
"""

import argparse
import asyncio
import sys
from datetime import UTC, datetime

from app.core.config import get_settings
from app.demo.data import DOCTORS, PATIENTS, STAFF
from app.repositories.database import create_client, ensure_indexes
from app.repositories.demo import seed_demo_data, seed_demo_positions


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--without-positions", action="store_true", help="nobody is sharing yet")
    args = parser.parse_args()
    settings = get_settings()
    if not settings.demo_mode or not settings.demo_password:
        sys.exit("Seeding needs DEMO_MODE=true and DEMO_PASSWORD in backend/.env.")
    client = create_client(settings.mongodb_uri)
    try:
        db = client[settings.mongodb_db]
        await ensure_indexes(db)
        now = datetime.now(UTC)
        counts = await seed_demo_data(db, now, settings.demo_password.get_secret_value())
        positions = 0
        if not args.without_positions:
            positions = await seed_demo_positions(db, now, settings.tracking_max_minutes)
    finally:
        await client.close()
    print("Seeded:", ", ".join(f"{n} {name}" for name, n in counts.items()))
    print(f"Simulated positions: {positions}")
    skipped = len(DOCTORS) + len(STAFF) + len(PATIENTS) - counts["users"]
    if skipped:
        print(f"Left out {skipped} demo account(s): real accounts already use those usernames.")
    print("Doctors: ", ", ".join(u for u, _ in DOCTORS))
    print("Staff:   ", ", ".join(u for u, _ in STAFF))
    print("Patients:", ", ".join(p[0] for p in PATIENTS))
    print("Password: the DEMO_PASSWORD value in backend/.env")


if __name__ == "__main__":
    asyncio.run(main())
