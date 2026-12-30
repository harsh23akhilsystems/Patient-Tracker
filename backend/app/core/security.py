"""Password hashing (stdlib scrypt), access tokens, and login throttling."""

import base64
import hashlib
import hmac
import secrets
import time
from datetime import UTC, datetime, timedelta

import jwt

_N, _R, _P = 2**14, 8, 1


def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{base64.b64encode(salt).decode()}${base64.b64encode(_scrypt(password, salt)).decode()}"


def verify_password(password: str, stored: str) -> bool:
    salt, digest = (base64.b64decode(part) for part in stored.split("$"))
    return hmac.compare_digest(_scrypt(password, salt), digest)


# Verified against when the username is unknown, so timing does not reveal
# which accounts exist.
DUMMY_HASH = hash_password(secrets.token_hex(16))


def create_token(user_id: str, secret: str, ttl_minutes: int) -> str:
    now = datetime.now(UTC)
    claims = {"sub": user_id, "iat": now, "exp": now + timedelta(minutes=ttl_minutes)}
    return jwt.encode(claims, secret, algorithm="HS256")


def decode_token(token: str, secret: str) -> str | None:
    """Return the user id, or None if the token is invalid or expired."""
    try:
        options = {"require": ["sub", "exp"]}
        return jwt.decode(token, secret, algorithms=["HS256"], options=options)["sub"]
    except jwt.PyJWTError:
        return None


class LoginThrottle:
    """Per-process limit on failed logins for a username."""

    def __init__(self, max_failures: int = 8, window_seconds: int = 300):
        self._max, self._window = max_failures, window_seconds
        self._failures: dict[str, list[float]] = {}

    def is_blocked(self, username: str) -> bool:
        return len(self._recent(username)) >= self._max

    def record_failure(self, username: str) -> None:
        attempts = [*self._recent(username), time.monotonic()]
        self._failures.pop(username, None)
        self._failures[username] = attempts  # now the newest entry
        if len(self._failures) > 10_000:  # bound memory under random-username floods
            del self._failures[next(iter(self._failures))]

    def reset(self, username: str) -> None:
        self._failures.pop(username, None)

    def _recent(self, username: str) -> list[float]:
        cutoff = time.monotonic() - self._window
        return [t for t in self._failures.get(username, []) if t > cutoff]
