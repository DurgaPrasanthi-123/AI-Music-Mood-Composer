"""Health check endpoint used by Render monitoring and frontend status indicator."""

from fastapi import APIRouter

from app.ai.groq_client import groq_client
from app.core.config import get_settings
from app.core.database import db_manager
from app.rag.retriever import rag_retriever

router = APIRouter(tags=["Health"])


@router.get("/health")
async def health_check() -> dict:
    settings = get_settings()
    return {
        "status": "ok" if db_manager.connected else "degraded",
        "app": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "database_connected": db_manager.connected,
        "groq_configured": groq_client.is_configured,
        "rag_mode": rag_retriever.mode,
        "rag_kb_count": len(rag_retriever.kb_records),
        "audio_provider": settings.AUDIO_PROVIDER,
        "hf_space_fallback_to_mock": settings.HF_SPACE_FALLBACK_TO_MOCK,
        "demo_mode_enabled": settings.DEMO_MODE_ENABLED,
    }
