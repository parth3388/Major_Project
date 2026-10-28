"""Application settings, loaded from environment variables / .env file."""

import logging
import secrets
from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)

MIN_PRODUCTION_SECRET_LENGTH = 32


class Settings(BaseSettings):
    app_name: str = "MindPulse AI"
    environment: str = "development"
    # Comma-separated list of origins allowed to call the API from a browser.
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Any SQLAlchemy URL; SQLite for local dev, e.g. postgresql+psycopg://...
    database_url: str = "sqlite:///./mindpulse.db"

    # Token signing key. Required in production; in other environments an
    # ephemeral random key is generated (tokens die on process restart).
    secret_key: str = ""
    access_token_expire_minutes: int = 60

    default_retention_days: int = 30
    max_retention_days: int = 365

    # Visual inference. min_confidence is a placeholder threshold on the top
    # 8-class softmax probability; it is NOT tuned on any dataset yet.
    visual_min_confidence: float = 0.5
    visual_face_min_size: int = 48
    visual_max_frame_bytes: int = 2_000_000
    visual_max_frame_pixels: int = 16_000_000

    model_config = SettingsConfigDict(
        env_prefix="MINDPULSE_", env_file=".env", extra="ignore"
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @model_validator(mode="after")
    def _check_secret(self) -> "Settings":
        production = self.environment.lower() == "production"
        if production and len(self.secret_key) < MIN_PRODUCTION_SECRET_LENGTH:
            raise ValueError(
                "MINDPULSE_SECRET_KEY must be set to at least "
                f"{MIN_PRODUCTION_SECRET_LENGTH} characters in production"
            )
        if not self.secret_key:
            self.secret_key = secrets.token_urlsafe(48)
            logger.warning(
                "MINDPULSE_SECRET_KEY not set; using an ephemeral key. "
                "Issued tokens become invalid when the process restarts."
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
