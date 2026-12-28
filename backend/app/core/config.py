"""Application configuration loaded from environment variables via pydantic-settings."""

from functools import lru_cache
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Strongly typed runtime settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # App
    APP_NAME: str = "AI Music Mood and Scene Composer API"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"
    ALLOWED_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # MongoDB Atlas
    MONGODB_URI: str = "mongodb://localhost:27017"
    MONGODB_DB_NAME: str = "ai_music_composer"

    # Security / Auth
    JWT_SECRET: str = "dev-only-change-this-secret-in-production-min-32-chars"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 1440
    AUDIO_URL_TOKEN_EXPIRE_MINUTES: int = 60
    DEMO_MODE_ENABLED: bool = True
    # Prometheus Metrics Authentication

    # Prometheus Metrics Authentication
    METRICS_USERNAME: str = ""
    METRICS_PASSWORD: str = ""


    # Groq Cloud API
    GROQ_API_KEY: str = ""
    GROQ_MODEL_PRIMARY: str = "openai/gpt-oss-120b"
    GROQ_MODEL_FAST: str = "openai/gpt-oss-20b"
    GROQ_TIMEOUT_SECONDS: float = 30.0

    # RAG Settings
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
    RAG_USE_FAISS: bool = True
    RAG_TOP_K: int = 12
    RAG_MIN_SCORE: float = 0.25
    FAISS_INDEX_PATH: str = "data/faiss_index/music_kb.index"
    FAISS_META_PATH: str = "data/faiss_index/music_kb_meta.json"
    KB_DIR: str = "data/knowledge_base"

    # Audio Generation Provider
    AUDIO_PROVIDER: str = "mock"  # mock | hf_space_musicgen | replicate | elevenlabs | stability
    DEFAULT_AUDIO_DURATION_SEC: int = 20
    MAX_AUDIO_DURATION_SEC: int = 60

    # Optional Hugging Face ZeroGPU Space (Gradio SDK) integration (kept backend-only)
    HF_SPACE_ID: str = ""
    HF_TOKEN: str = ""
    HF_SPACE_MAX_DURATION_SEC: int = 15
    HF_SPACE_TIMEOUT_SECONDS: float = 120.0
    HF_SPACE_FALLBACK_TO_MOCK: bool = True

    REPLICATE_API_TOKEN: str = ""
    REPLICATE_MUSIC_MODEL: str = (
        "meta/musicgen:671ac645ce5e552cc63a54a2bbff63fcf798043055d2dac5fc9e36a837eedcfb"
    )
    ELEVENLABS_API_KEY: str = ""
    ELEVENLABS_MUSIC_MODEL: str = "music_v1"
    STABILITY_API_KEY: str = ""

    # Storage
    STORAGE_BACKEND: str = "gridfs"

    # Rate limits (per minute per user)
    RATE_LIMIT_COMPOSE_PER_MIN: int = 15
    RATE_LIMIT_AUDIO_PER_MIN: int = 10

    @field_validator("AUDIO_PROVIDER")
    @classmethod
    def normalize_provider(cls, value: str) -> str:
        allowed = {"mock", "hf_space_musicgen", "replicate", "elevenlabs", "stability"}
        lowered = value.strip().lower()
        return lowered if lowered in allowed else "mock"

    @property
    def allowed_origins_list(self) -> List[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    """Return cached settings singleton."""
    return Settings()
