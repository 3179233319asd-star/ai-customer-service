from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Enterprise AI Customer Service System"
    app_env: Literal["development", "test", "staging", "production"] = "development"
    app_debug: bool = False
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    api_v1_prefix: str = "/api/v1"
    cors_origins: str = "http://localhost:5173"

    jwt_secret_key: str = Field(min_length=8, default="change-me")
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 1440
    password_hash_scheme: str = "bcrypt"

    mysql_host: str = "localhost"
    mysql_port: int = 3306
    mysql_database: str = "ai_customer_service"
    mysql_user: str = "app_user"
    mysql_password: str = "change-me"
    database_url_override: str | None = Field(default=None, alias="DATABASE_URL")
    database_echo: bool = False
    database_pool_size: int = 10
    database_max_overflow: int = 20
    database_pool_recycle_seconds: int = 1800

    chroma_host: str = "localhost"
    chroma_port: int = 8001
    chroma_persist_directory: str = "./backend/storage/chroma"
    chroma_collection_name: str = "customer_service_knowledge"

    embedding_provider: str = "openai-compatible"
    embedding_model: str = "bge-m3"
    embedding_api_base: str = "http://localhost:11434/v1"
    embedding_api_key: str = "change-me"
    embedding_batch_size: int = Field(default=16, gt=0)
    embedding_timeout_seconds: int = Field(default=30, gt=0)

    vector_store_provider: str = "chroma"

    llm_provider: str = "openai-compatible"
    llm_model: str = "qwen-plus"
    llm_api_base: str = "https://api.openai.com/v1"
    llm_api_key: str = "change-me"
    llm_timeout_seconds: int = 60
    llm_max_tokens: int = 2048
    llm_temperature: float = 0.2

    rag_top_k: int = 5
    rag_similarity_threshold: float = 0.35
    rag_max_context_tokens: int = 6000
    rag_history_turns: int = 6
    rag_chunk_size: int = 800
    rag_chunk_overlap: int = 120
    rag_route_top_k: int = 3
    rag_route_threshold: float = 0.3

    max_question_length: int = 500
    daily_question_limit: int = 100
    sse_heartbeat_seconds: int = 15
    sse_stream_timeout_seconds: int = 120

    upload_directory: str = "./backend/storage/uploads"
    max_upload_size_mb: int = 20
    allowed_upload_extensions: str = ".txt,.md,.pdf"

    log_level: str = "INFO"
    log_json: bool = False

    @computed_field  # type: ignore[prop-decorator]
    @property
    def database_url(self) -> str:
        """Return the configured async SQLAlchemy database URL."""

        if self.database_url_override:
            return self.database_url_override
        return (
            f"mysql+asyncmy://{self.mysql_user}:{self.mysql_password}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}"
        )

    @property
    def cors_origin_list(self) -> list[str]:
        """Return parsed CORS origins."""

        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def public_paths(self) -> tuple[str, ...]:
        """Paths that do not require authentication middleware."""

        return (
            "/",
            "/docs",
            "/redoc",
            "/openapi.json",
            f"{self.api_v1_prefix}/health",
            f"{self.api_v1_prefix}/auth/register",
            f"{self.api_v1_prefix}/auth/login",
        )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""

    return Settings()
