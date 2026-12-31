from app.api.dependencies import CurrentStaff, Dashboard, Hospitals
from app.api.routes.queue import queue_router
from app.api.schemas import DashboardOut, HospitalChange

router = queue_router("staff")


@router.put("/hospital", response_model=DashboardOut)
async def set_hospital(
    body: HospitalChange, staff: CurrentStaff, hospitals: Hospitals, service: Dashboard
):
    await hospitals.update(staff, body.model_dump())
    return await service.dashboard(staff)
