"""All MongoDB access lives here; services never build queries."""

from app.repositories.appointments import AppointmentRepository
from app.repositories.hospitals import HospitalRepository
from app.repositories.invites import InviteRepository
from app.repositories.tracking import TrackingRepository
from app.repositories.users import UserRepository

__all__ = [
    "AppointmentRepository",
    "HospitalRepository",
    "InviteRepository",
    "TrackingRepository",
    "UserRepository",
]
