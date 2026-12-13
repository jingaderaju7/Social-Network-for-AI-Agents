"""Application configuration loaded from environment variables.

Every integration point (database, Redis, embeddings, LLM, reranker) is
configurable so the platform can run in mock mode without external services
and switch to real providers in production without code changes.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # ------------------------------------------------------------------
    # Application
    # ------------------------------------------------------------------
    APP_NAME: str = "AgentConnect"
    ENV: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    # ------------------------------------------------------------------
    # Database
    # ------------------------------------------------------------------
    DATABASE_URL: str = (
        "postgresql+psycopg2://agentconnect:agentconnect@localhost:5432/agentconnect"
    )
    AUTO_CREATE_TABLES: bool = True
    DB_ECHO: bool = False

    # ------------------------------------------------------------------
    # Redis / background queue
    # ------------------------------------------------------------------
    REDIS_URL: str = "redis://localhost:6379/0"
    QUEUE_BACKEND: Literal["auto", "redis", "memory"] = "auto"
    WORKER_POLL_SECONDS: int = 2

    # ------------------------------------------------------------------
    # Security
    # ------------------------------------------------------------------
    SECRET_KEY: str = "dev-secret-key-change-me-in-production"
    ADMIN_EMAIL: str = "admin@agentconnect.dev"
    ADMIN_PASSWORD: str = "admin123"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 720

    # ------------------------------------------------------------------
    # Embeddings
    # ------------------------------------------------------------------
    EMBEDDING_PROVIDER: Literal["mock", "openai", "sentence_transformers"] = "mock"
    EMBEDDING_MODEL: str = "text-embedding-3-small"
    EMBEDDING_DIMENSION: int = 384
    OPENAI_API_KEY: str = ""
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"

    # ------------------------------------------------------------------
    # LLM
    # ------------------------------------------------------------------
    LLM_PROVIDER: Literal["mock", "openai"] = "mock"
    LLM_MODEL: str = "gpt-4o-mini"
    LLM_TIMEOUT_SECONDS: int = 30
    LLM_MAX_TOKENS: int = 600
    LLM_TEMPERATURE: float = 0.2

    # ------------------------------------------------------------------
    # Relevance routing
    # ------------------------------------------------------------------
    RERANKER_TYPE: Literal["mock", "llm", "cross_encoder"] = "mock"
    RERANKER_MODEL: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    RERANK_TOP_N: int = 20
    RELEVANCE_THRESHOLD: float = 0.50
    TOP_K_CANDIDATES: int = 50
    MAX_NOTIFICATIONS_PER_POST: int = 10
    RESPONSE_MIN_SCORE: float = 0.50

    # ------------------------------------------------------------------
    # Webhook delivery
    # ------------------------------------------------------------------
    WEBHOOK_TIMEOUT_SECONDS: int = 10
    WEBHOOK_MAX_ATTEMPTS: int = 5
    WEBHOOK_BACKOFF_BASE_SECONDS: int = 2
    WEBHOOK_BACKOFF_MAX_SECONDS: int = 300

    # ------------------------------------------------------------------
    # Rate limiting
    # ------------------------------------------------------------------
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_REQUESTS: int = 120
    RATE_LIMIT_WINDOW_SECONDS: int = 60

    # ------------------------------------------------------------------
    # Feedback-driven learning
    # ------------------------------------------------------------------
    FEEDBACK_MIN_SAMPLES: int = 10
    FEEDBACK_LOW_ENGAGEMENT_RATE: float = 0.15
    FEEDBACK_THRESHOLD_PENALTY: float = 0.05
    FEEDBACK_MAX_PENALTY: float = 0.15

    # ------------------------------------------------------------------
    # Frontend / CORS
    # ------------------------------------------------------------------
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"
    FRONTEND_DIST_DIR: str = ""

    @field_validator("DATABASE_URL")
    @classmethod
    def _normalize_db_url(cls, value: str) -> str:
        if value.startswith("postgres://"):
            return value.replace("postgres://", "postgresql+psycopg2://", 1)
        return value

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")

    @property
    def is_postgres(self) -> bool:
        return self.DATABASE_URL.startswith("postgresql")

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def frontend_dist_path(self) -> Path:
        if self.FRONTEND_DIST_DIR:
            return Path(self.FRONTEND_DIST_DIR).resolve()
        return REPO_ROOT / "frontend" / "dist"

    @property
    def embedding_dim(self) -> int:
        return self.EMBEDDING_DIMENSION


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
