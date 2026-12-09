"""Governance, configuration status (no secrets), retention, and audit log routes."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_accessible_recording, get_current_user
from app.core.config import get_settings
from app.core.security import EncryptionService
from app.db.session import get_db
from app.models.domain import AuditLog, User
from app.services.audit_service import log_audit_event

router = APIRouter(prefix="/settings", tags=["settings"])


class RetentionUpdate(BaseModel):
    retention_days: int = Field(..., ge=1, le=3650)
    is_private: Optional[bool] = None


@router.get("/status")
def get_system_status(current_user: User = Depends(get_current_user)):
    """Return backend configuration status without ever exposing secrets."""
    settings = get_settings()
    enc = EncryptionService()
    return {
        "app_name": settings.APP_NAME,
        "gemini_configured": settings.is_gemini_configured,
        "gemini_model": settings.GEMINI_MODEL,
        "smtp_configured": settings.is_smtp_configured,
        "database_backend": "sqlite" if settings.effective_database_url.startswith("sqlite") else "postgresql",
        "storage_backend": settings.STORAGE_BACKEND,
        "encryption_at_rest_enabled": enc.enabled,
        "max_upload_size_mb": settings.MAX_UPLOAD_SIZE_MB,
        "audio_chunk_seconds": settings.AUDIO_CHUNK_SECONDS,
        "audio_overlap_seconds": settings.AUDIO_OVERLAP_SECONDS,
        "default_retention_days": settings.DEFAULT_RETENTION_DAYS,
        "current_user_role": current_user.role,
    }


@router.patch("/recordings/{recording_id}/retention")
def update_recording_retention(
    recording_id: str,
    payload: RetentionUpdate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = get_accessible_recording(recording_id, current_user, db)
    if rec.uploaded_by != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Only owner or admin can alter retention settings.")

    rec.retention_days = payload.retention_days
    if payload.is_private is not None:
        rec.is_private = payload.is_private
    db.commit()

    log_audit_event(
        db,
        action="recording.retention_update",
        resource_type="recording",
        resource_id=rec.id,
        user=current_user,
        details={"retention_days": rec.retention_days, "is_private": rec.is_private},
        ip_address=client_ip(request),
    )
    return {"id": rec.id, "retention_days": rec.retention_days, "is_private": rec.is_private}


@router.get("/audit-logs")
def list_audit_logs(
    limit: int = Query(default=60, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(AuditLog)
    if current_user.role not in {"admin", "reviewer"}:
        query = query.filter(AuditLog.user_id == current_user.id)
    rows = query.order_by(AuditLog.created_at.desc()).limit(limit).all()
    return [
        {
            "id": r.id,
            "user_email": r.user_email,
            "action": r.action,
            "resource_type": r.resource_type,
            "resource_id": r.resource_id,
            "details": r.details_json,
            "ip_address": r.ip_address,
            "created_at": r.created_at,
        }
        for r in rows
    ]
