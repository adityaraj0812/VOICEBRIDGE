"""FastAPI dependencies for authentication, role-based access control, and private recording access."""

from typing import Callable, Optional

from fastapi import Depends, HTTPException, Query, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session, joinedload

from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.domain import Recording, User

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    token_query: Optional[str] = Query(default=None, alias="token"),
    db: Session = Depends(get_db),
) -> User:
    """Resolve authenticated user from Bearer header or query token (for audio/PDF streams)."""
    raw_token = credentials.credentials if credentials else token_query
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_access_token(raw_token)
    if not payload or not payload.get("sub"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.query(User).filter(User.id == payload["sub"], User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or inactive.",
        )
    return user


def require_roles(*allowed_roles: str) -> Callable[[User], User]:
    """RBAC dependency restricting route access to specific user roles."""

    def _checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role}' does not have permission for this action.",
            )
        return user

    return _checker


def get_accessible_recording(
    recording_id: str,
    user: User,
    db: Session,
) -> Recording:
    """Fetch a non-deleted recording and enforce private recording access rules."""
    rec = (
        db.query(Recording)
        .options(joinedload(Recording.workspace))
        .filter(Recording.id == recording_id, Recording.is_deleted.is_(False))
        .first()
    )
    if not rec:
        raise HTTPException(status_code=404, detail="Recording not found.")

    if rec.is_private:
        if rec.uploaded_by != user.id and user.role not in {"admin", "reviewer"}:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: this recording is private.",
            )
    return rec


def client_ip(request: Request) -> str:
    if request.client and request.client.host:
        return request.client.host
    return ""
