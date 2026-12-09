"""Workspace listing routes."""

from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.domain import User, Workspace
from app.schemas.recording import WorkspaceOut

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


@router.get("", response_model=List[WorkspaceOut])
def list_workspaces(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return db.query(Workspace).order_by(Workspace.mode.desc()).all()
