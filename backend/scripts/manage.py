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

from app.core.config import BACKEND_DIR, Settings, get_settings
from app.demo.places import PLACES, parse_place
from app.domain.phone import normalize_phone
from app.main import utc_now
from app.repositories import AppointmentRepository, HospitalRepository, UserRepository
from app.repositories.database import create_client, ensure_indexes
from app.services.accounts import ROLES, AccountService

ENV_FILE = BACKEND_DIR / ".env"


def account_service(db, clock=utc_now) -> AccountService:
    return AccountService(
        UserRepository(db), HospitalRepository(db), AppointmentRepository(db), clock
    )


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


async def add_patient(accounts: AccountService, demo_password: str) -> str:
    doctors = await accounts.doctors()
    if not doctors:
        raise ValueError("There are no doctors yet. Run scripts/setup.sh or add one first.")
    usernames = [d["username"] for d in doctors]

    def doctor_name(text: str) -> str:
        if text.lower() not in usernames:
            raise ValueError(f"Choose one of: {', '.join(usernames)}.")
        return text.lower()

    name = ask("Patient's full name", str)
    username = ask("Username for signing in", str, name.split()[0].lower())
    if await accounts.is_taken(username):
        raise ValueError(f"Username '{username.lower()}' is already taken.")
    phone = ask("Mobile number (Enter to skip)", normalize_phone, optional=True)
    print("Areas:", ", ".join(PLACES))
    origin = ask("Location (an area above, or latitude, longitude)", parse_place)
    print("Doctors:", ", ".join(f"{d['username']} ({d['name']})" for d in doctors))
    doctor = ask("Doctor's username", doctor_name, usernames[0])
    wait = ask("Appointment in how many minutes", minutes, "60")
    reason = ask("Reason", str, "Consultation")

    await accounts.add_user("patient", username, name, demo_password, phone=phone)
    at = datetime.now(UTC) + timedelta(minutes=wait)
    await accounts.add_appointment(username, doctor, at, reason, origin)
    return (
        f"Added {name}, seeing {doctor} at {at.astimezone():%H:%M}.\n"
        f"Sign in as '{username.lower()}' with the DEMO_PASSWORD in backend/.env."
    )


async def set_password(accounts: AccountService, who: str, password: str, env_file=ENV_FILE) -> str:
    if who.strip().lower() == "demo":
        # Kept in .env as well, because seeding sets it again from there.
        text = env_with_demo_password(env_file, password)
        changed = await accounts.set_demo_password(password)
        env_file.write_text(text)
    else:
        changed = await accounts.set_password(who, password)
    return f"Password changed for {changed} account(s)."


def env_with_demo_password(env_file, password: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9._-]+", password):
        raise ValueError("For the demo accounts use only letters, numbers, and . _ -")
    text, found = re.subn(
        r"(?m)^DEMO_PASSWORD=.*$", f"DEMO_PASSWORD={password}", env_file.read_text()
    )
    if not found:
        raise ValueError(f"There is no DEMO_PASSWORD line in {env_file}.")
    return text


async def check_passwords(accounts: AccountService) -> str:
    if weak := await accounts.easy_passwords():
        raise ValueError(
            f"Easy passwords: {', '.join(weak)}.\nChange them first: in VS Code, "
            "Terminal > Run Task > Change password. Type demo to change every demo account."
        )
    return "No easy passwords found."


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


async def execute(
    args: argparse.Namespace, accounts: AccountService, settings: Settings, password: str
) -> str:
    """Carries out one command and returns what to print."""
    match args.command:
        case "add-patient":
            if not settings.demo_mode or not settings.demo_password:
                raise ValueError("add-patient needs DEMO_MODE=true and DEMO_PASSWORD.")
            return await add_patient(accounts, settings.demo_password.get_secret_value())
        case "add-user":
            await accounts.add_user(args.role, args.username, args.name, password, phone=args.phone)
            return f"Added {args.role} '{args.username.strip().lower()}'."
        case "set-password":
            return await set_password(accounts, args.username, password)
        case "check-passwords":
            return await check_passwords(accounts)
        case "add-appointment":
            at = datetime.now(UTC) + timedelta(minutes=args.in_minutes)
            origin = parse_place(args.location) if args.location else None
            await accounts.add_appointment(args.patient, args.doctor, at, args.reason, origin)
            return f"Booked {args.patient} with {args.doctor} at {at.astimezone():%d %b %H:%M}."
    raise ValueError(f"Unknown command '{args.command}'.")


async def run(args: argparse.Namespace, password: str) -> str:
    settings = get_settings()
    client = create_client(settings.mongodb_uri)
    try:
        db = client[settings.mongodb_db]
        await ensure_indexes(db)
        return await execute(args, account_service(db), settings, password)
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
