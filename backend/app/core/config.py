"""Settings read from the environment and the repo-root .env file."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", env_ignore_empty=True, extra="ignore")

    mongodb_uri: str = Field(min_length=1)
    mongodb_db_name: str = Field(min_length=1)
    app_env: str = "development"
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:5173"

    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.5-flash-lite"
    llm_timeout_seconds: float = Field(20, gt=0, le=60)
    embedding_model: str = "gemini-embedding-001"
    embedding_dim: int = Field(768, ge=64, le=3072)
    ai_rate_limit_per_minute: int = Field(10, gt=0)

    @model_validator(mode="after")
    def production_rules(self) -> "Settings":
        if self.app_env == "production" and not all(
            o.startswith("https://") for o in self.cors_origin_list
        ):
            raise ValueError("CORS_ORIGINS must be https URLs when APP_ENV=production")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
