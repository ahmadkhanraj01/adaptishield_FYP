"""FastAPI application entry point: ``uvicorn backend.main:app``.

Decision logic stays in ``layer*/`` and ``adaptishield_pipeline.py``. This
module wires configuration, error handling, CORS and the routers together.
"""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.analytics import router as analytics_router
from backend.api.attacks import router as attacks_router
from backend.api.auth import router as auth_router
from backend.api.episodes import router as episodes_router
from backend.api.health import router as health_router
from backend.api.policy import router as policy_router
from backend.api.proposals import router as proposals_router
from backend.api.ws import router as ws_router
from backend.db.session import get_session_factory
from backend.errors import install_error_handlers
from backend.services.engine import EngineService
from backend.services.hub import Hub
from backend.settings import Settings, get_settings
from utils.engine_log import quiet_stdout

logger = logging.getLogger("adaptishield.backend")


def create_app(
    settings: Settings | None = None,
    engine_service: EngineService | None = None,
) -> FastAPI:
    config = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # Probe output contains attacker text and belongs in the database, not
        # in the service log. The engine logger is silenced, not deleted.
        quiet_stdout()

        hub = Hub()
        hub.bind_loop(asyncio.get_running_loop())
        engine = engine_service or EngineService(
            config, get_session_factory(), hub
        )
        # The app owns the socket fan-out; a test-supplied service uses it too.
        engine.hub = hub
        app.state.hub = hub
        app.state.engine = engine
        engine.start()

        logger.info("backend started")
        try:
            yield
        finally:
            engine.stop()
            logger.info("backend stopped")

    app = FastAPI(
        title="AdaptiShield API",
        version="0.1.0-draft",
        lifespan=lifespan,
    )
    app.state.settings = config

    install_error_handlers(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(attacks_router)
    app.include_router(episodes_router)
    app.include_router(ws_router)
    app.include_router(proposals_router)
    app.include_router(policy_router)
    app.include_router(analytics_router)
    return app


app = create_app()
