"""Natural-language transcript search routes."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_accessible_recording, get_current_user
from app.db.session import get_db
from app.models.domain import User
from app.schemas.search import SearchRequest, SearchResponseOut
from app.services.audit_service import log_audit_event
from app.services.search_service import execute_search

router = APIRouter(prefix="/search", tags=["search"])


@router.post("", response_model=SearchResponseOut)
def search_transcripts(
    payload: SearchRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.recording_id:
        get_accessible_recording(payload.recording_id, current_user, db)

    res = execute_search(
        db=db,
        query=payload.query,
        recording_id=payload.recording_id,
        use_ai=payload.use_ai,
    )
    log_audit_event(
        db,
        action="search.query",
        resource_type="recording" if payload.recording_id else "workspace",
        resource_id=payload.recording_id or "unified",
        user=current_user,
        details={"query": payload.query, "mode_used": res.mode_used, "hits": len(res.hits)},
        ip_address=client_ip(request),
    )
    return res
