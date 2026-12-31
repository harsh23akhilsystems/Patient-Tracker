"""Application errors and their translation to one consistent JSON shape:
{"error": {"code": "...", "message": "..."}}
"""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pymongo.errors import PyMongoError

logger = logging.getLogger(__name__)


class AppError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


class UsernameTaken(ValueError):
    def __init__(self, username: str):
        super().__init__(f"Username '{username}' is already taken.")


def not_found(what: str) -> AppError:
    return AppError(404, "not_found", f"{what} was not found.")


def _body(code: str, message: str) -> dict:
    return {"error": {"code": code, "message": message}}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError):
        return JSONResponse(_body(exc.code, exc.message), exc.status)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        # Field names and reasons only: never echo submitted values back.
        parts = [
            f"{'.'.join(str(p) for p in e['loc'] if p != 'body') or 'body'}: {e['msg']}"
            for e in exc.errors()
        ]
        return JSONResponse(_body("validation_error", "; ".join(parts)), 422)

    @app.exception_handler(PyMongoError)
    async def _db(request: Request, exc: PyMongoError):
        logger.error("Database error on %s: %s", request.url.path, type(exc).__name__)
        return JSONResponse(
            _body("database_unavailable", "The database is unavailable. Try again shortly."), 503
        )

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        logger.exception("Unhandled error on %s", request.url.path, exc_info=exc)
        return JSONResponse(_body("internal_error", "Something went wrong on the server."), 500)
