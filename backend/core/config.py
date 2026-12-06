"""Centralised, environment-driven configuration."""
from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(ROOT_DIR / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "MindPulse AI"
    environment: str = "development"  # development | production | test
    debug: bool = False
    log_level: str = "INFO"

    # Database: SQLite by default (zero setup); use PostgreSQL in production.
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'mindpulse.db').as_posix()}"
    db_pool_size: int = 5
    db_max_overflow: int = 10

    # Auth
    secret_key: str = ""  # REQUIRED in production; dev fallback is generated per-process
    jwt_algorithm: str = "HS256"
    session_hours: int = 24
    remember_me_days: int = 30
    cookie_name: str = "mp_session"
    cookie_secure: bool = False  # set true when served over HTTPS
    cookie_samesite: str = "lax"
    require_email_verification: bool = True  # block sign-in until the email link is clicked
    reset_token_minutes: int = 30
    verify_token_hours: int = 48

    # CORS / frontend
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    frontend_url: str = "http://localhost:5173"

    # Email (optional). Without SMTP_HOST, links are written to the server log.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = True
    mail_from: str = "MindPulse AI <no-reply@mindpulse.local>"

    # Rate limits (requests, window seconds)
    rate_limit_enabled: bool = True
    auth_rate_limit: int = 10
    auth_rate_window: int = 60
    predict_rate_limit: int = 30
    predict_rate_window: int = 60

    # Uploads
    max_image_mb: int = 5
    max_audio_mb: int = 15

    # ML models
    face_model_path: str = str(ROOT_DIR / "backend" / "ml" / "models" / "emotion_model.keras")
    audio_model_path: str = str(ROOT_DIR / "backend" / "ml" / "models" / "audio_emotion_model.pkl")

    @field_validator("environment")
    @classmethod
    def _lower_env(cls, value: str) -> str:
        return value.lower()

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    if not settings.secret_key:
        if settings.is_production:
            raise RuntimeError("SECRET_KEY must be set when ENVIRONMENT=production")
        import secrets

        # Ephemeral dev key: sessions reset on restart. Never used in production.
        object.__setattr__(settings, "secret_key", secrets.token_urlsafe(48))
    if settings.is_production and not settings.cookie_secure:
        raise RuntimeError("COOKIE_SECURE must be true when ENVIRONMENT=production")
    return settings
