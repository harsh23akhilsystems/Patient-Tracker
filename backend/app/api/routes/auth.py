from fastapi import APIRouter

from app.api.dependencies import Auth
from app.api.schemas import LoginRequest, LoginResponse

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=LoginResponse)
async def login(body: LoginRequest, auth: Auth):
    token, user = await auth.login(body.username, body.password)
    return {"access_token": token, "user": user}
