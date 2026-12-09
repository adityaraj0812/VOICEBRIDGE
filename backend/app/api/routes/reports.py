"""Editable report versioning and PDF export routes."""

from datetime import datetime, timezone
import re
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_accessible_recording, get_current_user
from app.db.session import get_db
from app.models.domain import Report, User
from app.schemas.report import ReportOut, ReportUpdateRequest
from app.services.audit_service import log_audit_event
from app.services.report_service import generate_report_pdf

router = APIRouter(tags=["reports"])


@router.get("/recordings/{recording_id}/reports", response_model=List[ReportOut])
def list_recording_reports(
    recording_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = get_accessible_recording(recording_id, current_user, db)
    return (
        db.query(Report)
        .filter(Report.recording_id == rec.id)
        .order_by(Report.version.desc())
        .all()
    )


@router.get("/reports/{report_id}", response_model=ReportOut)
def get_report(
    report_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")
    get_accessible_recording(report.recording_id, current_user, db)
    return report


@router.patch("/reports/{report_id}", response_model=ReportOut)
def update_report(
    report_id: str,
    payload: ReportUpdateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")
    rec = get_accessible_recording(report.recording_id, current_user, db)

    if payload.create_new_version:
        max_ver = (
            db.query(Report)
            .filter(Report.recording_id == rec.id)
            .order_by(Report.version.desc())
            .first()
        )
        next_version = (max_ver.version if max_ver else report.version) + 1
        new_report = Report(
            recording_id=rec.id,
            title=(payload.title or report.title).strip(),
            version=next_version,
            workspace_mode=report.workspace_mode,
            content_json=payload.content_json if payload.content_json is not None else dict(report.content_json),
            human_review_status=payload.human_review_status or report.human_review_status,
            reviewer_notes=payload.reviewer_notes if payload.reviewer_notes is not None else report.reviewer_notes,
            reviewed_by=current_user.id if payload.human_review_status == "reviewed_approved" else report.reviewed_by,
            reviewed_at=datetime.now(timezone.utc) if payload.human_review_status == "reviewed_approved" else report.reviewed_at,
            created_by=current_user.id,
        )
        db.add(new_report)
        db.commit()
        db.refresh(new_report)
        target = new_report
    else:
        if payload.title is not None:
            report.title = payload.title.strip()
        if payload.content_json is not None:
            report.content_json = payload.content_json
        if payload.reviewer_notes is not None:
            report.reviewer_notes = payload.reviewer_notes
        if payload.human_review_status is not None:
            report.human_review_status = payload.human_review_status
            report.reviewed_by = current_user.id
            report.reviewed_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(report)
        target = report

    log_audit_event(
        db,
        action="report.update",
        resource_type="report",
        resource_id=target.id,
        user=current_user,
        details={"version": target.version, "review_status": target.human_review_status},
        ip_address=client_ip(request),
    )
    return target


@router.get("/reports/{report_id}/pdf")
def export_report_pdf(
    report_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")
    rec = get_accessible_recording(report.recording_id, current_user, db)

    pdf_bytes = generate_report_pdf(report, rec)
    safe_name = re.sub(r"[^a-zA-Z0-9_-]", "_", report.title)[:60] or "voicebridge_report"
    filename = f"{safe_name}_v{report.version}.pdf"

    log_audit_event(
        db,
        action="report.export_pdf",
        resource_type="report",
        resource_id=report.id,
        user=current_user,
        details={"filename": filename, "version": report.version},
        ip_address=client_ip(request),
    )

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
