"""FastAPI application factory for IANKHIM ULTRA."""

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.db.connection import DatabaseManager


def create_app(custom_settings: Settings | None = None) -> FastAPI:
    """Create and configure a FastAPI application instance."""
    settings = custom_settings or get_settings()

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI) -> AsyncIterator[None]:
        """Initialize runtime directories, logging, and SQLite database on startup."""
        settings.ensure_runtime_directories()
        logger = configure_logging(settings.log_level, settings.logs_dir)
        db = DatabaseManager(settings.database_path)
        db.initialize()
        app_instance.state.db = db
        logger.info(
            "%s v%s starting in %s mode (provider=%s, device=%s, db=%s)",
            settings.app_name,
            settings.app_version,
            settings.deployment_mode,
            settings.inference_provider,
            settings.inference_device,
            settings.database_path,
        )
        yield
        logger.info("%s shutting down.", settings.app_name)

    app = FastAPI(
        title=settings.app_name,
        description=settings.app_tagline,
        version=settings.app_version,
        lifespan=lifespan,
    )

    if custom_settings is not None:
        app.dependency_overrides[get_settings] = lambda: custom_settings

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(api_v1_router)
    return app


app = create_app()
