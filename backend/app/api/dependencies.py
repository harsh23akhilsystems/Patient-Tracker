"""Wiring: builds services per request and enforces authentication and roles."""

from typing import Annotated

from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.errors import AppError
from app.repositories import (
    AppointmentRepository,
    HospitalRepository,
    InviteRepository,
    TrackingRepository,
    UserRepository,
)
from app.services.auth import AuthService
from app.services.dashboard import DashboardService
from app.services.hospitals import HospitalService
from app.services.invites import InviteService
from app.services.patients import PatientService
from app.services.tracking import PatientTrackingService
from app.services.visits import VisitService

_bearer = HTTPBearer(auto_error=False)


def auth_service(request: Request) -> AuthService:
    state = request.app.state
    return AuthService(UserRepository(state.db), state.settings, state.login_throttle)


def tracking_service(request: Request) -> PatientTrackingService:
    s = request.app.state
    return PatientTrackingService(
        UserRepository(s.db),
        AppointmentRepository(s.db),
        HospitalRepository(s.db),
        TrackingRepository(s.db),
        s.router,
        s.settings,
        s.clock,
    )


def dashboard_service(request: Request) -> DashboardService:
    s = request.app.state
    return DashboardService(
        UserRepository(s.db),
        AppointmentRepository(s.db),
        HospitalRepository(s.db),
        TrackingRepository(s.db),
        InviteRepository(s.db),
        s.settings,
        s.clock,
    )


def hospital_service(request: Request) -> HospitalService:
    db = request.app.state.db
    return HospitalService(
        HospitalRepository(db), AppointmentRepository(db), TrackingRepository(db)
    )


def visit_service(request: Request) -> VisitService:
    s = request.app.state
    return VisitService(
        UserRepository(s.db),
        AppointmentRepository(s.db),
        TrackingRepository(s.db),
        InviteRepository(s.db),
        s.clock,
    )


def invite_service(request: Request) -> InviteService:
    s = request.app.state
    return InviteService(
        UserRepository(s.db),
        AppointmentRepository(s.db),
        InviteRepository(s.db),
        TrackingRepository(s.db),
        s.clock,
    )


def patient_service(request: Request) -> PatientService:
    s = request.app.state
    return PatientService(UserRepository(s.db), AppointmentRepository(s.db), s.settings, s.clock)


async def current_user(
    auth: Annotated[AuthService, Depends(auth_service)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> dict:
    if credentials is None:
        raise AppError(401, "not_authenticated", "Sign in to continue.")
    return await auth.authenticate(credentials.credentials)


async def current_invite(
    invites: Annotated[InviteService, Depends(invite_service)],
    x_visit_token: Annotated[str, Header(max_length=100)],
) -> dict:
    return await invites.resolve(x_visit_token)


def require_role(role: str):
    async def check(user: Annotated[dict, Depends(current_user)]) -> dict:
        if user["role"] != role:
            raise AppError(403, "forbidden", f"Your account does not have {role} access.")
        return user

    return check


CurrentPatient = Annotated[dict, Depends(require_role("patient"))]
CurrentStaff = Annotated[dict, Depends(require_role("staff"))]
Auth = Annotated[AuthService, Depends(auth_service)]
Tracking = Annotated[PatientTrackingService, Depends(tracking_service)]
Dashboard = Annotated[DashboardService, Depends(dashboard_service)]
Hospitals = Annotated[HospitalService, Depends(hospital_service)]
Visits = Annotated[VisitService, Depends(visit_service)]
Patients = Annotated[PatientService, Depends(patient_service)]
Invites = Annotated[InviteService, Depends(invite_service)]
CurrentInvite = Annotated[dict, Depends(current_invite)]
