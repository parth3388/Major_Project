import logging
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from backend.api.routes import analyses, auth, predict
from backend.core.config import get_settings
from backend.core.errors import register_exception_handlers
from backend.core.logging import add_request_logging, setup_logging
from backend.db.session import engine


@asynccontextmanager
async def lifespan(_: FastAPI):
    s = get_settings()
    if s.require_email_verification and not s.smtp_host:
        logging.getLogger("mindpulse").warning(
            "Email verification is required but SMTP_HOST is not set: verification links are only printed in this log."
        )
    with engine.connect() as conn:  # fail fast if the database is unreachable
        conn.execute(text("SELECT 1"))
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    setup_logging()

    app = FastAPI(
        title="MindPulse AI API",
        description="Facial expression and vocal signal analysis with user accounts.",
        version="2.0.0",
        lifespan=lifespan,
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None if settings.is_production else "/redoc",
        openapi_url=None if settings.is_production else "/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-Requested-With"],
    )
    add_request_logging(app)
    register_exception_handlers(app)

    api = APIRouter(prefix="/api")
    api.include_router(auth.router)
    api.include_router(analyses.router)
    api.include_router(predict.router)

    @api.get("/health", tags=["health"])
    def health():
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "healthy", "database": "ok"}

    app.include_router(api)
    return app


app = create_app()
