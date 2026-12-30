import asyncio
import logging

from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import (
    DUMMY_HASH,
    LoginThrottle,
    create_token,
    decode_token,
    verify_password,
)
from app.repositories.repositories import UserRepository

logger = logging.getLogger(__name__)


class AuthService:
    def __init__(self, users: UserRepository, settings: Settings, throttle: LoginThrottle):
        self._users, self._settings, self._throttle = users, settings, throttle

    async def login(self, username: str, password: str) -> tuple[str, dict]:
        username = username.strip().lower()
        if self._throttle.is_blocked(username):
            raise AppError(
                429, "too_many_attempts", "Too many failed sign-ins. Wait 5 minutes and try again."
            )
        # Counted before the slow check, so that a burst of requests cannot slip past the limit.
        self._throttle.record_failure(username)
        user = await self._users.by_username(username)
        stored = user["password_hash"] if user else DUMMY_HASH
        # scrypt is CPU-bound: keep it off the event loop.
        matches = await asyncio.to_thread(verify_password, password, stored)
        if not user or not matches:
            logger.info("Failed sign-in")
            raise AppError(401, "invalid_credentials", "Username or password is incorrect.")
        self._throttle.reset(username)
        secret = self._settings.jwt_secret.get_secret_value()
        return create_token(user["_id"], secret, self._settings.jwt_ttl_minutes), user

    async def authenticate(self, token: str) -> dict:
        user_id = decode_token(token, self._settings.jwt_secret.get_secret_value())
        user = await self._users.by_id(user_id) if user_id else None
        if not user:
            raise AppError(401, "not_authenticated", "Your session has ended. Sign in again.")
        return user
