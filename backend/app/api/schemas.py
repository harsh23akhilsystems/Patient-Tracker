"""HTTP request and response contracts."""

from datetime import datetime
from typing import Literal

from pydantic import AliasChoices, AwareDatetime, BaseModel, ConfigDict, Field

from app.domain.appointments import AppointmentStatus
from app.domain.geo import Coordinates, Reading
from app.domain.intelligence import Classification


class RequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class LoginRequest(RequestModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=200)


class StartTrackingRequest(RequestModel):
    # Literal True: a request without explicit consent is rejected.
    consent: Literal[True]


class LocationUpdate(RequestModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    accuracy_m: float = Field(ge=0, le=100_000)
    fix_age_s: float = Field(0, ge=0, le=600)
    source: Literal["device", "simulated"]

    def to_reading(self) -> Reading:
        position = Coordinates(self.lat, self.lng)
        return Reading(position, self.accuracy_m, self.fix_age_s, self.source)


class StatusChange(RequestModel):
    status: AppointmentStatus


class PhoneChange(RequestModel):
    phone: str = Field(min_length=1, max_length=30)


class Deletion(RequestModel):
    appointment_ids: list[str] = Field(min_length=1, max_length=200)


class NewPatient(RequestModel):
    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=1, max_length=30)
    doctor_id: str = Field(min_length=1, max_length=100)
    scheduled_at: AwareDatetime
    reason: str = Field("", max_length=200)
    demo_area: str | None = Field(None, max_length=60)


class HospitalChange(RequestModel):
    name: str = Field(min_length=1, max_length=120)
    address: str = Field(min_length=1, max_length=300)
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)


class UserOut(BaseModel):
    name: str
    username: str
    role: Literal["patient", "doctor", "staff"]


class LoginResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: UserOut


class HospitalOut(BaseModel):
    id: str = Field(validation_alias=AliasChoices("_id", "id"))
    name: str
    address: str
    lat: float
    lng: float


class LocationOut(BaseModel):
    lat: float
    lng: float
    accuracy_m: float
    low_accuracy: bool
    source: Literal["device", "simulated"]
    captured_at: datetime


class RouteOut(BaseModel):
    distance_m: float
    eta_at: datetime
    computed_at: datetime
    path: list[list[float]]


class TrackingOut(BaseModel):
    state: Literal["not_sharing", "awaiting_fix", "live", "stale"]
    started_at: datetime | None
    expires_at: datetime | None
    location: LocationOut | None
    straight_line_m: float | None
    route: RouteOut | None
    routing_status: Literal["pending", "ok", "unavailable"]


class PointOut(BaseModel):
    lat: float
    lng: float


class PatientAppointmentOut(BaseModel):
    id: str
    scheduled_at: datetime
    status: AppointmentStatus
    reason: str
    doctor_name: str
    hospital: HospitalOut
    tracking: TrackingOut
    classification: Classification
    minutes_late: int
    demo_origin: PointOut | None


class AssessmentOut(BaseModel):
    classification: Classification
    reason: str
    minutes_late: int


class InviteOut(BaseModel):
    created_at: datetime
    declined: bool


class NewInviteOut(BaseModel):
    token: str
    phone: str
    expires_at: datetime


class QueuePlaceOut(BaseModel):
    number: int  # by appointment time
    new_number: int | None  # by arrival; only while waiting
    ahead: int | None
    expected_start: datetime | None
    arrived_at: datetime | None
    minutes_late: int
    is_late: bool


class QueueAppointmentOut(BaseModel):
    id: str
    patient_name: str
    phone: str | None
    invite: InviteOut | None
    doctor_name: str
    scheduled_at: datetime
    status: AppointmentStatus
    completed_at: datetime | None
    reason: str
    allowed_statuses: list[AppointmentStatus]
    tracking: TrackingOut
    in_hospital: bool
    assessment: AssessmentOut | None
    queue: QueuePlaceOut


class AdviceOut(BaseModel):
    action: str
    message: str
    appointment_id: str | None


class DashboardOut(BaseModel):
    generated_at: datetime
    public_url: str | None  # for request links, while scripts/share.sh runs
    hospital: HospitalOut
    arrival_radius_m: float  # "in hospital" means this close
    advice: AdviceOut | None  # doctors only
    appointments: list[QueueAppointmentOut]


class DoctorOut(BaseModel):
    id: str = Field(validation_alias=AliasChoices("_id", "id"))
    name: str


class PatientOptionsOut(BaseModel):
    doctors: list[DoctorOut]
    demo_areas: list[str]  # start points for simulated journeys; empty outside demo mode


class NewPatientOut(BaseModel):
    appointment_id: str
    dashboard: DashboardOut


class PublicConfig(BaseModel):
    demo_mode: bool
    tracking_max_minutes: int
