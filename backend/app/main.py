"""FastAPI application entrypoint for VOICEBRIDGE."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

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
from app.core.config import BACKEND_DIR, get_settings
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


# Serve built React SPA when frontend/dist exists (single-URL production deployments)
_FRONTEND_DIST = (BACKEND_DIR.parent / "frontend" / "dist").resolve()
if _FRONTEND_DIST.is_dir() and (_FRONTEND_DIST / "index.html").is_file():
    _ASSETS_DIR = _FRONTEND_DIST / "assets"
    if _ASSETS_DIR.is_dir():
        app.mount("/assets", StaticFiles(directory=str(_ASSETS_DIR)), name="frontend-assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        if full_path.startswith("api/") or full_path == "api":
            raise HTTPException(status_code=404, detail="Not found.")
        candidate = (_FRONTEND_DIST / full_path).resolve()
        if candidate != _FRONTEND_DIST and _FRONTEND_DIST in candidate.parents and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(_FRONTEND_DIST / "index.html"))
