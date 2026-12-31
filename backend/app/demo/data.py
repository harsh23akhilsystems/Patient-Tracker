"""Fictional demo data. No real people; the hospital does not exist, although its
coordinates are a real point in central New Delhi so that road routing works."""

from datetime import datetime, timedelta

from app.core.security import hash_password
from app.demo.places import PLACES

HOSPITAL = {
    "_id": "demo-hospital",
    "name": "Lotus Care Hospital (Demo)",
    "address": "Connaught Place, New Delhi",
    "lat": 28.6304,
    "lng": 77.2177,
}

DOCTORS = [
    ("dr.mehra", "Dr. Kavita Mehra"),
    ("dr.iyer", "Dr. Arjun Iyer"),
    ("dr.bansal", "Dr. Sunita Bansal"),
]
STAFF = [("reception", "Meera Joshi")]

# username, name, doctor, minutes from now, reason, status, start point: a place, or metres
# from the hospital, so that some are in hospital wherever the hospital is.
PATIENTS = [
    ("neha", "Neha Kapoor", "dr.mehra", -45, "Blood pressure review", "completed", None),
    ("vikram", "Vikram Singh", "dr.mehra", 10, "Cardiology follow-up", "scheduled",
     PLACES["Faridabad"]),  # far, will be late
    ("rohan", "Rohan Das", "dr.mehra", 30, "ECG results", "scheduled",
     PLACES["Karol Bagh"]),  # close by
    ("ananya", "Ananya Rao", "dr.mehra", 45, "Annual check-up", "scheduled",
     PLACES["Hauz Khas"]),
    ("farah", "Farah Khan", "dr.mehra", 75, "Medication review", "scheduled",
     PLACES["Gurugram"]),
    ("joseph", "Joseph Mathew", "dr.mehra", 90, "Chest pain consultation", "scheduled",
     PLACES["Rohini"]),
    ("priya", "Priya Nair", "dr.iyer", 20, "Skin allergy", "scheduled",
     PLACES["Ghaziabad"]),
    ("aarav", "Aarav Khanna", "dr.iyer", 35, "Acne follow-up", "scheduled", 40),  # in hospital
    ("zoya", "Zoya Ansari", "dr.bansal", 15, "Migraine follow-up", "scheduled",
     PLACES["Lajpat Nagar"]),
    ("geeta", "Geeta Chauhan", "dr.bansal", 20, "Joint pain", "scheduled", 90),  # just outside
    ("sunil", "Sunil Yadav", "dr.bansal", 25, "Diabetes review", "scheduled", 20),  # in hospital
    ("kabir", "Kabir Malhotra", "dr.bansal", 60, "Back pain", "scheduled",
     PLACES["Noida"]),
    ("imran", "Imran Qureshi", "dr.bansal", 85, "Fever and cough", "scheduled",
     PLACES["Narela"]),
    # Dr. Bansal's morning so far, so that every kind of patient can be seen at once.
    ("devika", "Devika Pillai", "dr.bansal", -75, "Skin rash", "completed", None),
    ("arjun", "Arjun Sethi", "dr.bansal", -60, "Vaccination", "completed", None),
    ("ritu", "Ritu Sharma", "dr.bansal", -45, "Ear pain", "no_show", None),
    ("pooja", "Pooja Reddy", "dr.bansal", -25, "Migraine", "scheduled", None),  # no news
    ("om", "Om Prakash", "dr.bansal", -30, "Blood sugar review", "checked_in", None),
    ("manoj", "Manoj Tiwari", "dr.bansal", -15, "Back pain", "in_progress", None),
    ("nisha", "Nisha Verma", "dr.bansal", -5, "Pregnancy check-up", "checked_in", None),
]  # fmt: skip

# Not sharing at first, for showing how a patient starts to.
NOT_SHARING = ("vikram", "rohan")
METRES_PER_DEGREE = 111_195  # of latitude

# Minutes from now of what has already happened to a patient.
HISTORY = {
    "neha": {"arrived_at": -50, "started_at": -44, "completed_at": -30},
    "devika": {"arrived_at": -80, "started_at": -74, "completed_at": -60},
    "arjun": {"arrived_at": -58, "started_at": -57, "completed_at": -43},
    "om": {"arrived_at": -3},  # came 27 minutes late
    "manoj": {"arrived_at": -20, "started_at": -6},
    "nisha": {"arrived_at": -12},  # came early
}


def start_point(origin: tuple[float, float] | int | None, hospital: dict) -> dict | None:
    if origin is None:
        return None
    if isinstance(origin, int):
        return {"lat": hospital["lat"] + origin / METRES_PER_DEGREE, "lng": hospital["lng"]}
    return {"lat": origin[0], "lng": origin[1]}


def build_demo_documents(
    now: datetime, password: str, hospital: dict = HOSPITAL
) -> dict[str, list[dict]]:
    hashed = hash_password(password)
    users = [
        {"_id": f"demo-{u}", "username": u, "name": n, "role": role,
         "hospital_id": HOSPITAL["_id"], "password_hash": hashed, "demo": True}
        for role, people in (("doctor", DOCTORS), ("staff", STAFF)) for u, n in people
    ] + [
        {"_id": f"demo-{u}", "username": u, "name": n, "role": "patient",
         "password_hash": hashed, "demo": True}
        for u, n, *_ in PATIENTS
    ]  # fmt: skip
    base = now.replace(second=0, microsecond=0)
    appointments = [
        {
            "_id": f"demo-appt-{username}",
            "patient_id": f"demo-{username}",
            "doctor_id": f"demo-{doctor}",
            "hospital_id": HOSPITAL["_id"],
            "scheduled_at": base + timedelta(minutes=offset),
            "reason": reason,
            "status": status,
            "demo_origin": start_point(origin, hospital),
            "demo": True,
        }
        | ({"completed_from": "in_progress"} if status == "completed" else {})
        | {k: base + timedelta(minutes=m) for k, m in HISTORY.get(username, {}).items()}
        for username, _, doctor, offset, reason, status, origin in PATIENTS
    ]
    return {"hospitals": [HOSPITAL | {"demo": True}], "users": users, "appointments": appointments}
