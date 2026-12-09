"""Analysis retrieval, human review workflow, and action item update routes."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session, joinedload

from app.api.deps import client_ip, get_accessible_recording, get_current_user
from app.db.session import get_db
from app.models.domain import ActionItem, AnalysisResult, Finding, User
from app.schemas.analysis import (
    ActionItemOut,
    ActionItemUpdate,
    AnalysisOut,
    FindingOut,
    ReviewStatusUpdate,
    SourceReferenceOut,
)
from app.services.audit_service import log_audit_event

router = APIRouter(tags=["analysis"])


def _to_analysis_out(analysis: AnalysisResult) -> AnalysisOut:
    findings_out = [
        FindingOut(
            id=f.id,
            finding_type=f.finding_type,
            title=f.title,
            description=f.description,
            why_differs=f.why_differs,
            alternative_explanations=f.alternative_explanations_json or [],
            uncertainty_note=f.uncertainty_note,
            source_references=[SourceReferenceOut.model_validate(r) for r in f.source_references],
        )
        for f in analysis.findings
    ]
    return AnalysisOut(
        id=analysis.id,
        recording_id=analysis.recording_id,
        workspace_mode=analysis.workspace_mode,
        executive_summary=analysis.executive_summary,
        source_claims=analysis.source_claims_json or [],
        ai_interpretations=analysis.ai_interpretations_json or [],
        topics=analysis.topics_json or [],
        unresolved_questions=analysis.unresolved_questions_json or [],
        chronological_overview=analysis.chronological_overview_json or [],
        agenda_discussions=analysis.agenda_discussions_json or [],
        decisions=analysis.decisions_json or [],
        speaker_contributions=analysis.speaker_contributions_json or [],
        uncertainty_indicators=analysis.uncertainty_indicators_json or [],
        model_name=analysis.model_name,
        status=analysis.status,
        human_review_status=analysis.human_review_status,
        reviewed_by=analysis.reviewed_by,
        reviewed_at=analysis.reviewed_at,
        created_at=analysis.created_at,
        findings=findings_out,
        action_items=[ActionItemOut.model_validate(a) for a in analysis.action_items],
    )


@router.get("/recordings/{recording_id}/analysis", response_model=AnalysisOut)
def get_recording_analysis(
    recording_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = get_accessible_recording(recording_id, current_user, db)
    analysis = (
        db.query(AnalysisResult)
        .options(
            joinedload(AnalysisResult.findings).joinedload(Finding.source_references),
            joinedload(AnalysisResult.action_items),
        )
        .filter(AnalysisResult.recording_id == rec.id)
        .order_by(AnalysisResult.created_at.desc())
        .first()
    )
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis has not been generated for this recording yet.")
    return _to_analysis_out(analysis)


@router.patch("/recordings/{recording_id}/analysis/review", response_model=AnalysisOut)
def update_analysis_review_status(
    recording_id: str,
    payload: ReviewStatusUpdate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = get_accessible_recording(recording_id, current_user, db)
    analysis = (
        db.query(AnalysisResult)
        .options(
            joinedload(AnalysisResult.findings).joinedload(Finding.source_references),
            joinedload(AnalysisResult.action_items),
        )
        .filter(AnalysisResult.recording_id == rec.id)
        .order_by(AnalysisResult.created_at.desc())
        .first()
    )
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found.")

    analysis.human_review_status = payload.human_review_status
    analysis.reviewed_by = current_user.id
    analysis.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(analysis)

    log_audit_event(
        db,
        action="analysis.review_status",
        resource_type="analysis",
        resource_id=analysis.id,
        user=current_user,
        details={"status": payload.human_review_status},
        ip_address=client_ip(request),
    )
    return _to_analysis_out(analysis)


@router.patch("/action-items/{item_id}", response_model=ActionItemOut)
def update_action_item(
    item_id: str,
    payload: ActionItemUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.query(ActionItem).filter(ActionItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Action item not found.")
    get_accessible_recording(item.recording_id, current_user, db)

    if payload.status is not None:
        item.status = payload.status
    if payload.description is not None:
        item.description = payload.description.strip()
    if payload.responsible_party is not None:
        item.responsible_party = payload.responsible_party.strip() or "Not explicitly stated"
    if payload.deadline is not None:
        item.deadline = payload.deadline.strip() or "Not explicitly stated"

    db.commit()
    db.refresh(item)
    return ActionItemOut.model_validate(item)
