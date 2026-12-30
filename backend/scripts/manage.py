"""Add your own doctors, staff, patients and appointments. Seeding never removes them.

Usage (from backend/); add-patient asks for everything, add-user for the password:
  .venv/bin/python -m scripts.manage add-patient
  .venv/bin/python -m scripts.manage add-user doctor dr.shah "Dr. Asha Shah"
  .venv/bin/python -m scripts.manage add-user staff frontdesk "Front Desk"
  .venv/bin/python -m scripts.manage add-user patient ravi "Ravi Kumar"
  .venv/bin/python -m scripts.manage add-appointment ravi dr.shah --in-minutes 45 --location Saket
  .venv/bin/python -m scripts.manage set-password harsh   (or: demo, for every demo account)
"""

import argparse
import asyncio
import re
import sys
from datetime import UTC, datetime, timedelta
from getpass import getpass
from uuid import uuid4

from pymongo.errors import DuplicateKeyError

from app.core.config import BACKEND_DIR, get_settings
from app.core.security import hash_password, verify_password
from app.demo_data import HOSPITAL
from app.demo_places import PLACES, parse_place
from app.domain.phone import normalize_phone
from app.repositories.database import create_client, ensure_indexes

ROLES = ("doctor", "staff", "patient")
MIN_PASSWORD = 8
MIN_NEW_PASSWORD = 12  # may protect a public address
ENV_FILE = BACKEND_DIR / ".env"


async def add_user(
    db,
    role: str,
    username: str,
    name: str,
    password: str,
    hospital_id: str = HOSPITAL["_id"],
    phone: str | None = None,
) -> str:
    username, name = username.strip().lower(), name.strip()  # sign-in lowercases usernames
    if role not in ROLES:
        raise ValueError(f"Role must be one of: {', '.join(ROLES)}.")
    if not username or not name or len(username) > 80:
        raise ValueError("Username (up to 80 characters) and name are required.")
    if not MIN_PASSWORD <= len(password) <= 200:
        raise ValueError(f"Password must be {MIN_PASSWORD} to 200 characters.")
    user = {
        "_id": f"user-{uuid4().hex}",
        "username": username,
        "name": name,
        "role": role,
        "password_hash": hash_password(password),
    }
    if phone:
        user["phone"] = normalize_phone(phone)
    if role != "patient":
        if not await db.hospitals.find_one({"_id": hospital_id}):
            raise ValueError(f"No hospital '{hospital_id}'. Run scripts/setup.sh first.")
        user["hospital_id"] = hospital_id
    try:
        await db.users.insert_one(user)
    except DuplicateKeyError:
        raise ValueError(f"Username '{username}' is already taken.") from None
    return user["_id"]


async def add_appointment(
    db,
    patient: str,
    doctor: str,
    at: datetime,
    reason: str,
    origin: tuple[float, float] | None = None,
) -> str:
    """`origin` is where a simulated journey starts; a real phone's GPS ignores it."""
    people = {}
    for role, username in (("patient", patient), ("doctor", doctor)):
        username = username.strip().lower()
        people[role] = await db.users.find_one({"username": username, "role": role})
        if not people[role]:
            raise ValueError(f"No {role} with username '{username}'.")
    appointment = {
        "_id": f"appt-{uuid4().hex}",
        "patient_id": people["patient"]["_id"],
        "doctor_id": people["doctor"]["_id"],
        "hospital_id": people["doctor"]["hospital_id"],
        "scheduled_at": at.replace(second=0, microsecond=0),
        "reason": reason,
        "status": "scheduled",
        "demo_origin": {"lat": origin[0], "lng": origin[1]} if origin else None,
        "created_at": datetime.now(UTC),
    }
    await db.appointments.insert_one(appointment)
    return appointment["_id"]


def ask(question: str, convert, default: str = "", optional: bool = False):
    """Repeat a question until the answer is usable."""
    while True:
        answer = input(f"{question}{f' [{default}]' if default else ''}: ").strip() or default
        try:
            if not answer and optional:
                return None
            if not answer:
                raise ValueError("Please type an answer.")
            return convert(answer)
        except ValueError as error:
            print(f"  {error}")


def minutes(text: str) -> int:
    try:
        value = int(text)
    except ValueError:
        raise ValueError("Type a whole number of minutes, such as 45.") from None
    if not 0 <= value <= 18 * 60:
        raise ValueError("Use 0 to 1080 minutes; later appointments are not on the dashboard yet.")
    return value


async def add_patient(db, demo_password: str) -> str:
    doctors = await db.users.find({"role": "doctor"}).sort("username", 1).to_list()
    if not doctors:
        raise ValueError("There are no doctors yet. Run scripts/setup.sh or add one first.")
    usernames = [d["username"] for d in doctors]

    def doctor_name(text: str) -> str:
        if text.lower() not in usernames:
            raise ValueError(f"Choose one of: {', '.join(usernames)}.")
        return text.lower()

    name = ask("Patient's full name", str)
    username = ask("Username for signing in", str, name.split()[0].lower())
    if await db.users.find_one({"username": username.lower()}):
        raise ValueError(f"Username '{username.lower()}' is already taken.")
    phone = ask("Mobile number (Enter to skip)", normalize_phone, optional=True)
    print("Areas:", ", ".join(PLACES))
    origin = ask("Location (an area above, or latitude, longitude)", parse_place)
    print("Doctors:", ", ".join(f"{d['username']} ({d['name']})" for d in doctors))
    doctor = ask("Doctor's username", doctor_name, usernames[0])
    wait = ask("Appointment in how many minutes", minutes, "60")
    reason = ask("Reason", str, "Consultation")

    await add_user(db, "patient", username, name, demo_password, phone=phone)
    at = datetime.now(UTC) + timedelta(minutes=wait)
    await add_appointment(db, username, doctor, at, reason, origin)
    return (
        f"Added {name}, seeing {doctor} at {at.astimezone():%H:%M}.\n"
        f"Sign in as '{username.lower()}' with the DEMO_PASSWORD in backend/.env."
    )


async def set_password(db, who: str, password: str, env_file=ENV_FILE) -> str:
    who = who.strip().lower()
    if not MIN_NEW_PASSWORD <= len(password) <= 200:
        raise ValueError(f"Use {MIN_NEW_PASSWORD} to 200 characters.")
    query = {"demo": True} if who == "demo" else {"username": who, "link_only": {"$ne": True}}
    if who == "demo":
        # Kept in .env as well, because seeding sets it again from there.
        if not re.fullmatch(r"[A-Za-z0-9._-]+", password):
            raise ValueError("For the demo accounts use only letters, numbers, and . _ -")
        text, found = re.subn(
            r"(?m)^DEMO_PASSWORD=.*$", f"DEMO_PASSWORD={password}", env_file.read_text()
        )
        if not found:
            raise ValueError(f"There is no DEMO_PASSWORD line in {env_file}.")
    result = await db.users.update_many(query, {"$set": {"password_hash": hash_password(password)}})
    if not result.matched_count:
        raise ValueError(f"No account '{who}'.")
    if who == "demo":
        env_file.write_text(text)
    return f"Password changed for {result.matched_count} account(s)."


async def easy_passwords(db) -> list[str]:
    """Accounts whose password is the published demo one or built from the username."""
    weak, checked = [], {}
    async for user in db.users.find({"link_only": {"$ne": True}}):
        name, stored = user["username"], user["password_hash"]
        if stored not in checked:
            checked[stored] = verify_password("demo-care-2026", stored)
        if checked[stored] or any(verify_password(name * n, stored) for n in (1, 2, 3)):
            weak.append(name)
    return weak


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="scripts.manage", description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("add-patient", help="answer questions to add a patient with a location")
    user = commands.add_parser("add-user", help="add a doctor, staff member or patient")
    user.add_argument("role", choices=ROLES)
    user.add_argument("username")
    user.add_argument("name", help='full name, in quotes: "Dr. Asha Shah"')
    user.add_argument("--phone", help="mobile number, for location requests")
    visit = commands.add_parser("add-appointment", help="give a doctor a patient to track")
    visit.add_argument("patient", help="patient username")
    visit.add_argument("doctor", help="doctor username")
    visit.add_argument("--in-minutes", type=int, default=60, help="from now (default 60)")
    visit.add_argument("--reason", default="Consultation")
    visit.add_argument("--location", help="simulated start: an area, or 'latitude, longitude'")
    change = commands.add_parser("set-password", help="change one account, or 'demo' for all demo")
    change.add_argument("username", nargs="?")
    commands.add_parser("check-passwords", help="fail if any account has an easy password")
    return parser.parse_args()


async def run(args: argparse.Namespace, password: str) -> str:
    settings = get_settings()
    client = create_client(settings.mongodb_uri)
    try:
        db = client[settings.mongodb_db]
        await ensure_indexes(db)
        if args.command == "add-patient":
            if not settings.demo_mode or not settings.demo_password:
                raise ValueError("add-patient needs DEMO_MODE=true and DEMO_PASSWORD.")
            return await add_patient(db, settings.demo_password.get_secret_value())
        if args.command == "add-user":
            await add_user(db, args.role, args.username, args.name, password, phone=args.phone)
            return f"Added {args.role} '{args.username.strip().lower()}'."
        if args.command == "set-password":
            return await set_password(db, args.username, password)
        if args.command == "check-passwords":
            if weak := await easy_passwords(db):
                raise ValueError(
                    f"Easy passwords: {', '.join(weak)}.\nChange them first: in VS Code, "
                    "Terminal > Run Task > Change password. Type demo to change every demo account."
                )
            return "No easy passwords found."
        at = datetime.now(UTC) + timedelta(minutes=args.in_minutes)
        origin = parse_place(args.location) if args.location else None
        await add_appointment(db, args.patient, args.doctor, at, args.reason, origin)
        return f"Booked {args.patient} with {args.doctor} at {at.astimezone():%d %b %H:%M}."
    finally:
        await client.close()


def main() -> None:
    args = parse_args()
    password = ""
    if args.command == "set-password" and not args.username:
        args.username = input("Username (or demo, for every demo account): ")
    if args.command in ("add-user", "set-password"):
        password = getpass("Password: ")
        if password != getpass("Repeat password: "):
            sys.exit("The passwords do not match.")
    try:
        print(asyncio.run(run(args, password)))
    except ValueError as error:
        sys.exit(str(error))
    except (KeyboardInterrupt, EOFError):
        sys.exit("\nCancelled.")


if __name__ == "__main__":
    main()
