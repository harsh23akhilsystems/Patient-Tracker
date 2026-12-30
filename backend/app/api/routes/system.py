from fastapi import APIRouter, Request

from app.api.schemas import PublicConfig

router = APIRouter(tags=["system"])


@router.get("/health")
async def health(request: Request) -> dict:
    await request.app.state.db.command("ping")  # PyMongoError becomes a 503
    return {"status": "ok"}


@router.get("/config", response_model=PublicConfig)
async def config(request: Request):
    return request.app.state.settings.model_dump(include={"demo_mode", "tracking_max_minutes"})
