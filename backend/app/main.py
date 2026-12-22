"""FastAPI application factory for IANKHIM ULTRA."""

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.core.security import ServerAccessTokenMiddleware
from app.db.connection import DatabaseManager
from app.knowledge.service import KnowledgeService
from app.studio.bridge import StudioBridgeManager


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
        app_instance.state.studio_bridge = StudioBridgeManager()
        kb_result = KnowledgeService(db=db, knowledge_dir=settings.knowledge_dir).index_directory()
        logger.info(
            "Knowledge index ready: docs=%d chunks=%d (indexed=%d, updated=%d, skipped=%d, removed=%d, %.1fms)",
            kb_result.total_documents,
            kb_result.total_chunks,
            kb_result.indexed,
            kb_result.updated,
            kb_result.skipped,
            kb_result.removed,
            kb_result.duration_ms,
        )
        if settings.deployment_mode == "server" and not settings.has_server_token:
            logger.warning(
                "SERVER_ACCESS_TOKEN is empty while DEPLOYMENT_MODE=server; "
                "API endpoints are currently unauthenticated."
            )
        logger.info(
            "%s v%s starting in %s mode (provider=%s, device=%s, profile=%s, db=%s)",
            settings.app_name,
            settings.app_version,
            settings.deployment_mode,
            settings.inference_provider,
            settings.inference_device,
            settings.hardware_profile,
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

    # Added before CORS so CORS wraps auth middleware (handles preflight OPTIONS).
    app.add_middleware(ServerAccessTokenMiddleware, settings=settings)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[
            "Content-Disposition",
            "X-Export-Archive-Name",
            "X-Export-File-Count",
            "X-Verification-Status",
        ],
    )

    register_exception_handlers(app)
    app.include_router(api_v1_router)
    return app


app = create_app()
