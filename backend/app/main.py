import logging
from collections.abc import Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pymongo.errors import PyMongoError

from app.api.routes import auth, doctor, patient, staff, system, visit
from app.core.config import Settings, get_settings
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging
from app.core.security import LoginThrottle
from app.repositories.database import create_client, ensure_indexes
from app.services.routing import OsrmRouter, RoutingProvider

logger = logging.getLogger(__name__)


def utc_now() -> datetime:
    return datetime.now(UTC)


def create_app(
    settings: Settings | None = None,
    router: RoutingProvider | None = None,
    clock: Callable[[], datetime] = utc_now,
) -> FastAPI:
    """Application factory; tests inject their own settings, router and clock."""
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        mongo = create_client(settings.mongodb_uri)
        app.state.db = mongo[settings.mongodb_db]
        try:
            await ensure_indexes(app.state.db)
        except PyMongoError:
            await mongo.close()
            logger.critical("Cannot reach MongoDB. Start it with: docker compose up -d --wait")
            raise
        async with httpx.AsyncClient(headers={"User-Agent": "patient-tracker-demo/1.0"}) as http:
            app.state.router = router or OsrmRouter(
                http,
                settings.osrm_base_url,
                settings.osrm_timeout_seconds,
                settings.osrm_min_interval_seconds,
            )
            logger.info("API ready (demo_mode=%s)", settings.demo_mode)
            yield
        await mongo.close()

    app = FastAPI(title="Patient Live Tracking API", version="1.0.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.clock = clock
    app.state.login_throttle = LoginThrottle()
    if settings.cors_origin_list:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origin_list,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
            allow_headers=["Authorization", "Content-Type", "X-Visit-Token"],
        )
    register_error_handlers(app)
    for module in (system, auth, patient, doctor, staff, visit):
        app.include_router(module.router, prefix="/api")
    return app
