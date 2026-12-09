"""FastAPI application entrypoint for VOICEBRIDGE."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import (
    analysis,
    auth,
    recordings,
    reports,
    search,
    settings as settings_routes,
    transcripts,
    workspaces,
)
from app.core.config import get_settings
from app.core.logging import logger
from app.db.base import Base
from app.db.seed import seed_database
from app.db.session import SessionLocal, engine


def init_db_and_seed() -> None:
    """Create tables if missing and seed demo workspaces/users/recordings."""
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logger.info("Initializing VOICEBRIDGE backend...")
    init_db_and_seed()
    yield
    logger.info("Shutting down VOICEBRIDGE backend.")


app_settings = get_settings()
app = FastAPI(
    title="VOICEBRIDGE API",
    description="From Conversations to Clarity — Institutional Audio Intelligence Platform",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=app_settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check():
    cfg = get_settings()
    return {
        "status": "ok",
        "service": "VOICEBRIDGE",
        "gemini_configured": cfg.is_gemini_configured,
        "gemini_model": cfg.GEMINI_MODEL,
    }


app.include_router(auth.router, prefix="/api")
app.include_router(workspaces.router, prefix="/api")
app.include_router(recordings.router, prefix="/api")
app.include_router(transcripts.router, prefix="/api")
app.include_router(analysis.router, prefix="/api")
app.include_router(search.router, prefix="/api")
app.include_router(reports.router, prefix="/api")
app.include_router(settings_routes.router, prefix="/api")
