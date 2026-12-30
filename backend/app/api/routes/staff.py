from app.api.dependencies import CurrentStaff, Dashboard
from app.api.routes.queue import queue_router
from app.api.schemas import DashboardOut, HospitalChange

router = queue_router("staff")


@router.put("/hospital", response_model=DashboardOut)
async def set_hospital(body: HospitalChange, staff: CurrentStaff, service: Dashboard):
    await service.set_hospital(staff, body.model_dump())
    return await service.dashboard(staff)
