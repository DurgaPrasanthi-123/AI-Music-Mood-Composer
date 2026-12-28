"""FastAPI application entrypoint for AI Music Mood and Scene Composer."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import get_settings
from app.core.database import db_manager
from app.core.exceptions import register_exception_handlers
from app.core.logging_config import setup_logging
from app.core.metrics import register_metrics
from app.rag.retriever import rag_retriever

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Startup and shutdown hooks managing MongoDB Atlas and RAG singleton."""
    settings = get_settings()
    setup_logging(debug=settings.DEBUG)
    logger.info("Starting %s (%s mode)...", settings.APP_NAME, settings.APP_ENV)

    rag_retriever.initialize()
    await db_manager.connect()
    yield
    await db_manager.disconnect()
    logger.info("Shutdown complete.")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        version="1.0.0",
        description="Backend API for AI-powered scene mood analysis, RAG music recommendations, prompt engineering, and AI audio generation.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    register_metrics(app)
    app.include_router(api_router, prefix=settings.API_V1_PREFIX)

    @app.get("/", tags=["Root"])
    async def root() -> dict:
        return {
            "service": settings.APP_NAME,
            "docs": "/docs",
            "health": f"{settings.API_V1_PREFIX}/health",
        }

    return app


app = create_app()
