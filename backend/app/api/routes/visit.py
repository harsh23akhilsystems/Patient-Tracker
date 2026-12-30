"""For patients who opened a location request link. The token arrives in a header, so
it stays out of access logs, and it reaches one appointment only."""

from fastapi import APIRouter

from app.api.dependencies import CurrentInvite, Invites, Tracking
from app.api.schemas import LocationUpdate, PatientAppointmentOut, StartTrackingRequest
from app.domain.geo import Coordinates

router = APIRouter(prefix="/visit", tags=["visit"])


def _private(view: dict) -> dict:
    """Links can be forwarded, so the medical reason is left out."""
    return view | {"reason": "Appointment"}


@router.get("", response_model=PatientAppointmentOut)
async def visit(invite: CurrentInvite, tracking: Tracking):
    return _private(await tracking.get(invite["patient_id"], invite["appointment_id"]))


@router.post("/tracking", response_model=PatientAppointmentOut, status_code=201)
async def allow(
    _: StartTrackingRequest, invite: CurrentInvite, tracking: Tracking, invites: Invites
):
    view = await tracking.start(invite["patient_id"], invite["appointment_id"])
    await invites.accepted(invite)
    return _private(view)


@router.delete("/tracking", response_model=PatientAppointmentOut)
async def stop(invite: CurrentInvite, tracking: Tracking):
    return _private(await tracking.stop(invite["patient_id"], invite["appointment_id"]))


@router.post("/decline", status_code=204)
async def decline(invite: CurrentInvite, invites: Invites) -> None:
    await invites.decline(invite)


@router.post("/location", response_model=PatientAppointmentOut)
async def send_location(body: LocationUpdate, invite: CurrentInvite, tracking: Tracking):
    return _private(
        await tracking.update_location(
            invite["patient_id"],
            invite["appointment_id"],
            Coordinates(body.lat, body.lng),
            body.accuracy_m,
            body.fix_age_s,
            body.source,
        )
    )
