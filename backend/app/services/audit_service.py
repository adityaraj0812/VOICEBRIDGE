"""Audit logging helper for recording access, edits, exports, and deletions."""

from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.models.domain import AuditLog, User


def log_audit_event(
    db: Session,
    action: str,
    resource_type: str,
    resource_id: str = "",
    user: Optional[User] = None,
    details: Optional[Dict[str, Any]] = None,
    ip_address: str = "",
) -> AuditLog:
    """Append an immutable audit log record."""
    entry = AuditLog(
        user_id=user.id if user else None,
        user_email=user.email if user else "system",
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details_json=details or {},
        ip_address=ip_address,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry
