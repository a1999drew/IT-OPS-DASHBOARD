"""
Centralised application settings.

Every value can be overridden with an environment variable of the same
name (see .env.example at the repo root). Defaults are chosen so the API
runs with zero configuration for local development:

    * DATABASE_URL      -> falls back to a local SQLite file
    * CELERY_BROKER_URL -> falls back to an in-memory broker with tasks
                           executed eagerly (synchronously, no worker
                           process required)

docker-compose.yml overrides both with real Postgres / Redis so the same
code path that runs on a laptop also runs "in production".
"""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "IT Operations Dashboard"
    ENVIRONMENT: str = "development"

    # --- Database -----------------------------------------------------
    DATABASE_URL: str = "sqlite:///./itops_dev.db"

    # --- Auth -----------------------------------------------------------
    SECRET_KEY: str = "dev-only-secret-change-me-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 8  # 8 hour shift-length tokens

    # --- Celery / async jobs --------------------------------------------
    CELERY_BROKER_URL: str = "memory://"
    CELERY_RESULT_BACKEND: str = "cache+memory://"
    CELERY_TASK_ALWAYS_EAGER: bool = True

    # --- CORS -------------------------------------------------------------
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"

    # --- AI assistant (optional) ------------------------------------------
    # If unset, the AI assistant module falls back to a local, dependency-free
    # heuristic summarizer/suggester (see app/ai_provider.py) so the feature
    # works out of the box with no external API key.
    ANTHROPIC_API_KEY: str | None = None
    ANTHROPIC_MODEL: str = "claude-sonnet-5"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
