"""Report creation, editing, versioning, and PDF export schemas."""

from datetime import datetime
from typing import Any, Dict, Literal, Optional

from pydantic import BaseModel, Field


class ReportOut(BaseModel):
    id: str
    recording_id: str
    title: str
    version: int
    workspace_mode: str
    content_json: Dict[str, Any]
    human_review_status: str
    reviewer_notes: str
    reviewed_by: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    created_by: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ReportUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    content_json: Optional[Dict[str, Any]] = None
    human_review_status: Optional[Literal["draft_ai", "in_review", "reviewed_approved"]] = None
    reviewer_notes: Optional[str] = None
    create_new_version: bool = False
