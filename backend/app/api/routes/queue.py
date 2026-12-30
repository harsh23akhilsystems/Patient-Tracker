"""The routes doctors and staff have in common. The role decides which appointments they reach."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.dependencies import Dashboard, Invites, Patients, Visits, require_role
from app.api.schemas import (
    DashboardOut,
    Deletion,
    NewInviteOut,
    NewPatient,
    NewPatientOut,
    PatientOptionsOut,
    PhoneChange,
    StatusChange,
)


def queue_router(role: str) -> APIRouter:
    router = APIRouter(prefix=f"/{role}", tags=[role])
    Viewer = Annotated[dict, Depends(require_role(role))]

    @router.get("/dashboard", response_model=DashboardOut)
    async def dashboard(viewer: Viewer, service: Dashboard):
        return await service.dashboard(viewer)

    @router.patch("/appointments/{appointment_id}/status", response_model=DashboardOut)
    async def change_status(
        appointment_id: str, body: StatusChange, viewer: Viewer, visits: Visits, service: Dashboard
    ):
        await visits.change_status(viewer, appointment_id, body.status)
        return await service.dashboard(viewer)

    @router.post("/appointments/{appointment_id}/reopen", response_model=DashboardOut)
    async def reopen(appointment_id: str, viewer: Viewer, visits: Visits, service: Dashboard):
        await visits.reopen(viewer, appointment_id)
        return await service.dashboard(viewer)

    @router.post("/appointments/delete", response_model=DashboardOut)
    async def delete_appointments(
        body: Deletion, viewer: Viewer, visits: Visits, service: Dashboard
    ):
        await visits.delete(viewer, body.appointment_ids)
        return await service.dashboard(viewer)

    @router.put("/appointments/{appointment_id}/phone", response_model=DashboardOut)
    async def set_phone(
        appointment_id: str, body: PhoneChange, viewer: Viewer, invites: Invites, service: Dashboard
    ):
        await invites.set_phone(viewer, appointment_id, body.phone)
        return await service.dashboard(viewer)

    @router.post(
        "/appointments/{appointment_id}/invite", response_model=NewInviteOut, status_code=201
    )
    async def request_location(appointment_id: str, viewer: Viewer, invites: Invites):
        return await invites.create(viewer, appointment_id)

    @router.get("/patients/options", response_model=PatientOptionsOut)
    async def patient_options(viewer: Viewer, patients: Patients):
        return await patients.options(viewer)

    @router.post("/patients", response_model=NewPatientOut, status_code=201)
    async def add_patient(body: NewPatient, viewer: Viewer, patients: Patients, service: Dashboard):
        appointment_id = await patients.add(viewer, **body.model_dump())
        return {"appointment_id": appointment_id, "dashboard": await service.dashboard(viewer)}

    return router
