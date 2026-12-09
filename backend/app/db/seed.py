"""Database seeding for single unified workspace (with automatic migration from legacy dual modes)."""

import shutil

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import logger
from app.models.domain import AnalysisResult, Recording, Report, User, Workspace

LEGACY_DEMO_EMAILS = (
    "admin@voicebridge.local",
    "investigator@voicebridge.local",
    "analyst@voicebridge.local",
    "reviewer@voicebridge.local",
)


def seed_database(db: Session) -> None:
    """Ensure the single unified workspace exists, migrate legacy recordings, and purge demo data."""
    unified_ws = db.query(Workspace).filter(Workspace.mode == "unified").first()
    if not unified_ws:
        unified_ws = Workspace(
            name="VOICEBRIDGE Private Workspace",
            mode="unified",
            description="Unified private workspace for audio transcription, objective analysis, search, and reporting.",
        )
        db.add(unified_ws)
        db.flush()

    # Purge any legacy demo recordings / audio / demo accounts
    demo_recordings = db.query(Recording).filter(Recording.is_demo.is_(True)).all()
    if demo_recordings:
        for rec in demo_recordings:
            db.delete(rec)
        logger.info("Removed %d legacy demo recording(s).", len(demo_recordings))

    demo_audio_dir = get_settings().storage_root / "audio" / "demo"
    if demo_audio_dir.exists():
        shutil.rmtree(demo_audio_dir, ignore_errors=True)

    legacy_users = db.query(User).filter(User.email.in_(LEGACY_DEMO_EMAILS)).all()
    if legacy_users:
        legacy_ids = [u.id for u in legacy_users]
        db.query(Recording).filter(Recording.uploaded_by.in_(legacy_ids)).update(
            {"uploaded_by": None, "is_private": False},
            synchronize_session=False,
        )
        for u in legacy_users:
            db.delete(u)
        logger.info("Removed %d legacy demo user account(s).", len(legacy_users))

    # Migrate any real recordings/analyses/reports from legacy dual modes into unified workspace
    legacy_workspaces = db.query(Workspace).filter(Workspace.mode != "unified").all()
    if legacy_workspaces:
        legacy_ws_ids = [w.id for w in legacy_workspaces]
        db.query(Recording).filter(Recording.workspace_id.in_(legacy_ws_ids)).update(
            {"workspace_id": unified_ws.id},
            synchronize_session=False,
        )
        db.query(AnalysisResult).filter(AnalysisResult.workspace_mode != "unified").update(
            {"workspace_mode": "unified"},
            synchronize_session=False,
        )
        db.query(Report).filter(Report.workspace_mode != "unified").update(
            {"workspace_mode": "unified"},
            synchronize_session=False,
        )
        for w in legacy_workspaces:
            db.delete(w)

    db.commit()
