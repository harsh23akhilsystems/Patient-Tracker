from fastapi import APIRouter

from app.api.dependencies import CurrentPatient, Tracking
from app.api.schemas import LocationUpdate, PatientAppointmentOut, StartTrackingRequest
from app.domain.geo import Coordinates

router = APIRouter(prefix="/patient/appointments", tags=["patient"])


@router.get("", response_model=list[PatientAppointmentOut])
async def my_appointments(patient: CurrentPatient, tracking: Tracking):
    return await tracking.list_appointments(patient["_id"])


@router.post("/{appointment_id}/tracking", response_model=PatientAppointmentOut, status_code=201)
async def start_sharing(
    appointment_id: str, _: StartTrackingRequest, patient: CurrentPatient, tracking: Tracking
):
    return await tracking.start(patient["_id"], appointment_id)


@router.delete("/{appointment_id}/tracking", response_model=PatientAppointmentOut)
async def stop_sharing(appointment_id: str, patient: CurrentPatient, tracking: Tracking):
    return await tracking.stop(patient["_id"], appointment_id)


@router.post("/{appointment_id}/location", response_model=PatientAppointmentOut)
async def send_location(
    appointment_id: str, body: LocationUpdate, patient: CurrentPatient, tracking: Tracking
):
    return await tracking.update_location(
        patient["_id"],
        appointment_id,
        Coordinates(body.lat, body.lng),
        body.accuracy_m,
        body.fix_age_s,
        body.source,
    )
