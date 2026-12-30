"""Fictional demo data. No real people; the hospital does not exist, although its
coordinates are a real point in central New Delhi so that road routing works."""

from datetime import datetime, timedelta

from app.core.security import hash_password
from app.demo_places import PLACES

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

# username, name, doctor, minutes from now, reason, status, simulated start point
PATIENTS = [
    ("neha", "Neha Kapoor", "dr.mehra", -45, "Blood pressure review", "completed", None),
    ("vikram", "Vikram Singh", "dr.mehra", 10, "Cardiology follow-up", "scheduled",
     (28.4089, 77.3178)),  # Faridabad: far, will be late
    ("rohan", "Rohan Das", "dr.mehra", 30, "ECG results", "scheduled",
     (28.6519, 77.1909)),  # Karol Bagh: close by
    ("ananya", "Ananya Rao", "dr.mehra", 45, "Annual check-up", "scheduled",
     (28.5494, 77.2001)),  # Hauz Khas
    ("farah", "Farah Khan", "dr.mehra", 75, "Medication review", "scheduled",
     (28.4595, 77.0266)),  # Gurugram
    ("joseph", "Joseph Mathew", "dr.mehra", 90, "Chest pain consultation", "scheduled",
     (28.7041, 77.1025)),  # Rohini
    ("priya", "Priya Nair", "dr.iyer", 20, "Skin allergy", "scheduled",
     (28.6692, 77.4538)),  # Ghaziabad
    ("zoya", "Zoya Ansari", "dr.bansal", 15, "Migraine follow-up", "scheduled",
     (28.5677, 77.2433)),  # Lajpat Nagar
    ("sunil", "Sunil Yadav", "dr.bansal", 25, "Diabetes review", "scheduled",
     (28.6735, 77.2890)),  # Shahdara
    ("harpreet", "Harpreet Gill", "dr.bansal", 40, "Knee pain", "scheduled",
     (28.6219, 77.0878)),  # Janakpuri
    ("lakshmi", "Lakshmi Menon", "dr.bansal", 50, "Thyroid results", "scheduled",
     (28.5245, 77.2066)),  # Saket
    ("kabir", "Kabir Malhotra", "dr.bansal", 60, "Back pain", "scheduled",
     (28.5700, 77.3260)),  # Noida Sector 18
    ("meenakshi", "Meenakshi Joshi", "dr.bansal", 70, "Asthma review", "scheduled",
     (28.5811, 77.0570)),  # Dwarka
    ("imran", "Imran Qureshi", "dr.bansal", 85, "Fever and cough", "scheduled",
     (28.8527, 77.0929)),  # Narela
    ("aditya", "Aditya Bhatt", "dr.bansal", 100, "Annual check-up", "scheduled",
     (28.4744, 77.5040)),  # Greater Noida
    # Dr. Bansal's morning so far, so that every kind of patient can be seen at once.
    ("devika", "Devika Pillai", "dr.bansal", -75, "Skin rash", "completed", None),
    ("arjun", "Arjun Sethi", "dr.bansal", -60, "Vaccination", "completed", None),
    ("ritu", "Ritu Sharma", "dr.bansal", -45, "Ear pain", "no_show", None),
    ("pooja", "Pooja Reddy", "dr.bansal", -25, "Migraine", "scheduled", None),  # no news
    ("om", "Om Prakash", "dr.bansal", -30, "Blood sugar review", "checked_in", None),
    ("manoj", "Manoj Tiwari", "dr.bansal", -15, "Back pain", "in_progress", None),
    ("nisha", "Nisha Verma", "dr.bansal", -5, "Pregnancy check-up", "checked_in", None),
    ("farhan", "Farhan Siddiqui", "dr.bansal", 5, "Chest infection", "scheduled",
     (28.4744, 77.5040)),  # Greater Noida: very late
    ("geeta", "Geeta Chauhan", "dr.bansal", 20, "Joint pain", "scheduled",
     (28.4595, 77.0266)),  # Gurugram: late
    # Spread over Delhi and the towns around it.
    ("aarav", "Aarav Khanna", "dr.iyer", 5, "Acne follow-up", "scheduled",
     PLACES["Karol Bagh"]),
    ("ishita", "Ishita Sen", "dr.iyer", 10, "Eczema review", "scheduled",
     PLACES["Manesar"]),
    ("rahul", "Rahul Chopra", "dr.iyer", 35, "Hair loss", "scheduled",
     PLACES["Civil Lines"]),
    ("sana", "Sana Sheikh", "dr.iyer", 40, "Skin patch test", "scheduled",
     PLACES["Sonipat"]),
    ("deepak", "Deepak Rawat", "dr.iyer", 50, "Fungal infection", "scheduled",
     PLACES["Mayur Vihar"]),
    ("kavya", "Kavya Reddy", "dr.iyer", 55, "Mole check", "scheduled",
     PLACES["Indirapuram"]),
    ("mohit", "Mohit Arora", "dr.iyer", 65, "Psoriasis review", "scheduled",
     PLACES["Punjabi Bagh"]),
    ("anjali", "Anjali Mishra", "dr.iyer", 80, "Rosacea", "scheduled",
     PLACES["Najafgarh"]),
    ("tariq", "Tariq Anwar", "dr.iyer", 95, "Allergy test", "scheduled",
     PLACES["Okhla"]),
    ("simran", "Simran Kaur", "dr.iyer", 110, "Wart removal", "scheduled",
     PLACES["Model Town"]),
    ("rajesh", "Rajesh Gupta", "dr.iyer", 125, "Burn dressing", "scheduled",
     PLACES["Ballabgarh"]),
    ("divya", "Divya Nambiar", "dr.iyer", 140, "Skin rash", "scheduled",
     PLACES["Mehrauli"]),
    ("nikhil", "Nikhil Jain", "dr.mehra", 105, "Blood pressure review", "scheduled",
     PLACES["Pitampura"]),
    ("shreya", "Shreya Ghosh", "dr.mehra", 120, "Palpitations", "scheduled",
     PLACES["Vasant Kunj"]),
    ("yusuf", "Yusuf Ali", "dr.mehra", 135, "Echo results", "scheduled",
     PLACES["Bahadurgarh"]),
    ("latika", "Latika Bose", "dr.mehra", 150, "Cholesterol review", "scheduled",
     PLACES["Nehru Place"]),
    ("gaurav", "Gaurav Saxena", "dr.mehra", 165, "Annual check-up", "scheduled",
     PLACES["Laxmi Nagar"]),
    ("bhavna", "Bhavna Patel", "dr.bansal", 115, "Thyroid review", "scheduled",
     PLACES["Paschim Vihar"]),
    ("suresh", "Suresh Nair", "dr.bansal", 130, "Joint pain", "scheduled",
     PLACES["Chandni Chowk"]),
    ("asma", "Asma Begum", "dr.bansal", 145, "Fever", "scheduled",
     PLACES["Noida"]),
]  # fmt: skip

# Minutes from now of what has already happened to a patient.
HISTORY = {
    "neha": {"arrived_at": -50, "started_at": -44, "completed_at": -30},
    "devika": {"arrived_at": -80, "started_at": -74, "completed_at": -60},
    "arjun": {"arrived_at": -58, "started_at": -57, "completed_at": -43},
    "om": {"arrived_at": -3},  # came 27 minutes late
    "manoj": {"arrived_at": -20, "started_at": -6},
    "nisha": {"arrived_at": -12},  # came early
}


def build_demo_documents(now: datetime, password: str) -> dict[str, list[dict]]:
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
            "demo_origin": {"lat": origin[0], "lng": origin[1]} if origin else None,
            "demo": True,
        }
        | ({"completed_from": "in_progress"} if status == "completed" else {})
        | {k: base + timedelta(minutes=m) for k, m in HISTORY.get(username, {}).items()}
        for username, _, doctor, offset, reason, status, origin in PATIENTS
    ]
    return {"hospitals": [HOSPITAL | {"demo": True}], "users": users, "appointments": appointments}


async def seed_demo_data(db, now: datetime, password: str) -> dict[str, int]:
    """Replace demo records only; anything not flagged as demo is left alone.
    Mobile numbers and a hospital address entered by staff are kept. A demo person whose
    username a real account uses is left out. Old records go last, so an interrupted run
    loses nothing and can simply be repeated."""
    documents = build_demo_documents(now, password)
    if await db.hospitals.find_one({"_id": HOSPITAL["_id"], "demo": {"$ne": True}}):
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
    ids = [f"demo-appt-{p[0]}" for p in PATIENTS]
    await db.tracking_sessions.delete_many({"appointment_id": {"$in": ids}})
    await db.tracking_invites.delete_many({"appointment_id": {"$in": ids}})
    await db.consent_events.delete_many({"appointment_id": {"$in": ids}})
    return {name: len(docs) for name, docs in documents.items()}
