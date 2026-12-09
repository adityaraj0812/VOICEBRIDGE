"""Recording upload, listing, metadata, Range-capable audio streaming, retry, and deletion routes."""

from datetime import datetime, timezone
from pathlib import Path
import re
from typing import List, Optional
import uuid

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, joinedload

from app.api.deps import client_ip, get_accessible_recording, get_current_user
from app.core.config import get_settings
from app.core.storage import get_storage_provider
from app.db.session import get_db
from app.models.domain import Recording, Speaker, TranscriptSegment, User, Workspace
from app.schemas.recording import (
    RecordingDetailOut,
    RecordingSummaryOut,
    SpeakerOut,
    TranscriptSegmentOut,
)
from app.services.analysis_helper import reanalyze_existing_transcript
from app.services.audit_service import log_audit_event
from app.services.audio_processor import (
    AudioValidationError,
    extract_audio_metadata,
    validate_audio_upload,
)
from app.services.pipeline import process_recording_pipeline

router = APIRouter(prefix="/recordings", tags=["recordings"])


def _to_summary(rec: Recording) -> RecordingSummaryOut:
    latest_report = rec.reports[0] if rec.reports else None
    return RecordingSummaryOut(
        id=rec.id,
        workspace_id=rec.workspace_id,
        workspace_mode=rec.workspace.mode,
        workspace_name=rec.workspace.name,
        title=rec.title,
        reference_code=rec.reference_code,
        recorded_date=rec.recorded_date,
        original_filename=rec.original_filename,
        mime_type=rec.mime_type,
        file_size_bytes=rec.file_size_bytes,
        duration_seconds=rec.duration_seconds,
        sample_rate=rec.sample_rate,
        channels=rec.channels,
        status=rec.status,
        status_detail=rec.status_detail,
        error_message=rec.error_message,
        is_demo=rec.is_demo,
        is_private=rec.is_private,
        retention_days=rec.retention_days,
        created_at=rec.created_at,
        updated_at=rec.updated_at,
        latest_report_status=latest_report.human_review_status if latest_report else None,
        latest_report_version=latest_report.version if latest_report else None,
        segment_count=len(rec.segments),
    )


@router.get("", response_model=List[RecordingSummaryOut])
def list_recordings(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = (
        db.query(Recording)
        .join(Workspace, Recording.workspace_id == Workspace.id)
        .options(
            joinedload(Recording.workspace),
            joinedload(Recording.reports),
            joinedload(Recording.segments),
        )
        .filter(Recording.is_deleted.is_(False))
    )
    if status_filter:
        query = query.filter(Recording.status == status_filter)

    if current_user.role not in {"admin", "reviewer"}:
        query = query.filter(
            (Recording.is_private.is_(False))
            | (Recording.uploaded_by == current_user.id)
        )

    rows = query.order_by(Recording.created_at.desc()).all()
    return [_to_summary(r) for r in rows]


@router.post("/upload", response_model=RecordingSummaryOut, status_code=status.HTTP_201_CREATED)
async def upload_recording(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    title: str = Form(...),
    reference_code: str = Form(default=""),
    recorded_date: str = Form(default=""),
    authorization_note: str = Form(default=""),
    is_private: bool = Form(default=True),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    workspace = db.query(Workspace).filter(Workspace.mode == "unified").first()
    if not workspace:
        workspace = Workspace(
            name="VOICEBRIDGE Private Workspace",
            mode="unified",
            description="Unified private workspace for audio transcription and analysis.",
        )
        db.add(workspace)
        db.flush()

    settings = get_settings()
    raw_bytes = await file.read()

    try:
        ext, canonical_mime = validate_audio_upload(
            filename=file.filename or "",
            content_type=file.content_type,
            header_bytes=raw_bytes[:64],
            file_size_bytes=len(raw_bytes),
            max_size_bytes=settings.max_upload_size_bytes,
        )
    except AudioValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    rec_id = str(uuid.uuid4())
    safe_base = re.sub(r"[^a-zA-Z0-9._-]", "_", Path(file.filename or "audio").stem)[:80]
    storage_key = f"audio/uploads/{rec_id}_{safe_base}{ext}"

    storage = get_storage_provider()
    storage.save_bytes(storage_key, raw_bytes)
    local_path = storage.resolve_local_path(storage_key)

    meta = extract_audio_metadata(local_path, ext)

    rec = Recording(
        id=rec_id,
        workspace_id=workspace.id,
        uploaded_by=current_user.id,
        title=title.strip() or (file.filename or "Untitled Recording"),
        reference_code=reference_code.strip(),
        recorded_date=recorded_date.strip() or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        authorization_note=authorization_note.strip(),
        original_filename=file.filename or f"recording{ext}",
        stored_path=storage_key,
        mime_type=canonical_mime,
        file_size_bytes=meta.file_size_bytes,
        duration_seconds=meta.duration_seconds,
        sample_rate=meta.sample_rate,
        channels=meta.channels,
        status="queued",
        status_detail="Queued for Gemini transcription and analysis",
        is_demo=False,
        is_private=is_private,
        retention_days=settings.DEFAULT_RETENTION_DAYS,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)

    log_audit_event(
        db,
        action="recording.upload",
        resource_type="recording",
        resource_id=rec.id,
        user=current_user,
        details={
            "filename": rec.original_filename,
            "workspace_mode": workspace.mode,
            "file_size_bytes": rec.file_size_bytes,
            "duration_seconds": rec.duration_seconds,
        },
        ip_address=client_ip(request),
    )

    background_tasks.add_task(process_recording_pipeline, rec.id)
    rec = (
        db.query(Recording)
        .options(joinedload(Recording.workspace), joinedload(Recording.reports), joinedload(Recording.segments))
        .filter(Recording.id == rec.id)
        .one()
    )
    return _to_summary(rec)


@router.get("/{recording_id}", response_model=RecordingDetailOut)
def get_recording_detail(
    recording_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = get_accessible_recording(recording_id, current_user, db)
    speakers = (
        db.query(Speaker)
        .filter(Speaker.recording_id == rec.id)
        .order_by(Speaker.default_label.asc())
        .all()
    )
    segments = (
        db.query(TranscriptSegment)
        .options(joinedload(TranscriptSegment.speaker))
        .filter(TranscriptSegment.recording_id == rec.id)
        .order_by(TranscriptSegment.segment_index.asc())
        .all()
    )

    log_audit_event(
        db,
        action="recording.view",
        resource_type="recording",
        resource_id=rec.id,
        user=current_user,
        ip_address=client_ip(request),
    )

    summary = _to_summary(rec)
    return RecordingDetailOut(
        **summary.model_dump(),
        authorization_note=rec.authorization_note,
        speakers=[
            SpeakerOut(
                id=s.id,
                recording_id=s.recording_id,
                default_label=s.default_label,
                custom_label=s.custom_label,
                display_label=s.display_label,
                role_or_note=s.role_or_note,
            )
            for s in speakers
        ],
        segments=[
            TranscriptSegmentOut(
                id=seg.id,
                recording_id=seg.recording_id,
                speaker_id=seg.speaker_id,
                speaker_label=seg.speaker.display_label if seg.speaker else "Speaker",
                segment_index=seg.segment_index,
                start_seconds=seg.start_seconds,
                end_seconds=seg.end_seconds,
                text=seg.text,
                original_text=seg.original_text,
                is_edited=seg.is_edited,
                chunk_index=seg.chunk_index,
            )
            for seg in segments
        ],
    )


@router.get("/{recording_id}/audio")
def stream_recording_audio(
    recording_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Stream original audio with HTTP Range support for precise timestamp seeking."""
    rec = get_accessible_recording(recording_id, current_user, db)
    storage = get_storage_provider()
    if not storage.exists(rec.stored_path):
        raise HTTPException(status_code=404, detail="Original audio file is missing from storage.")

    file_path = storage.resolve_local_path(rec.stored_path)
    file_size = file_path.stat().st_size
    range_header = request.headers.get("range")

    if range_header:
        match = re.match(r"bytes=(\d+)-(\d*)", range_header)
        if not match:
            return Response(status_code=416, headers={"Content-Range": f"bytes */{file_size}"})
        start = int(match.group(1))
        end = int(match.group(2)) if match.group(2) else file_size - 1
        end = min(end, file_size - 1)
        if start >= file_size or start > end:
            return Response(status_code=416, headers={"Content-Range": f"bytes */{file_size}"})

        length = end - start + 1

        def _iter_range():
            with file_path.open("rb") as f:
                f.seek(start)
                remaining = length
                while remaining > 0:
                    chunk = f.read(min(65536, remaining))
                    if not chunk:
                        break
                    remaining -= len(chunk)
                    yield chunk

        headers = {
            "Content-Range": f"bytes {start}-{end}/{file_size}",
            "Accept-Ranges": "bytes",
            "Content-Length": str(length),
        }
        return StreamingResponse(_iter_range(), status_code=206, media_type=rec.mime_type, headers=headers)

    def _iter_full():
        with file_path.open("rb") as f:
            while True:
                chunk = f.read(65536)
                if not chunk:
                    break
                yield chunk

    return StreamingResponse(
        _iter_full(),
        media_type=rec.mime_type,
        headers={
            "Accept-Ranges": "bytes",
            "Content-Length": str(file_size),
        },
    )


@router.post("/{recording_id}/retry", response_model=RecordingSummaryOut)
def retry_recording_processing(
    recording_id: str,
    request: Request,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = get_accessible_recording(recording_id, current_user, db)

    rec.status = "queued"
    rec.status_detail = "Re-queued for Gemini processing"
    rec.error_message = None
    db.commit()

    log_audit_event(
        db,
        action="recording.retry",
        resource_type="recording",
        resource_id=rec.id,
        user=current_user,
        ip_address=client_ip(request),
    )

    background_tasks.add_task(process_recording_pipeline, rec.id)
    rec = (
        db.query(Recording)
        .options(joinedload(Recording.workspace), joinedload(Recording.reports), joinedload(Recording.segments))
        .filter(Recording.id == rec.id)
        .one()
    )
    return _to_summary(rec)


@router.post("/{recording_id}/reanalyze")
def reanalyze_recording(
    recording_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = get_accessible_recording(recording_id, current_user, db)
    result = reanalyze_existing_transcript(db, rec)
    log_audit_event(
        db,
        action="recording.reanalyze",
        resource_type="recording",
        resource_id=rec.id,
        user=current_user,
        ip_address=client_ip(request),
    )
    return {"status": "completed", "analysis_id": result.id}


@router.delete("/{recording_id}")
def delete_recording(
    recording_id: str,
    request: Request,
    permanent: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = get_accessible_recording(recording_id, current_user, db)
    if rec.uploaded_by != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Only the owner or an administrator can delete this recording.")

    if permanent:
        storage = get_storage_provider()
        storage.delete(rec.stored_path)
        db.delete(rec)
        db.commit()
    else:
        rec.is_deleted = True
        rec.deleted_at = datetime.now(timezone.utc)
        db.commit()

    log_audit_event(
        db,
        action="recording.delete",
        resource_type="recording",
        resource_id=recording_id,
        user=current_user,
        details={"permanent": permanent},
        ip_address=client_ip(request),
    )
    return {"deleted": True, "permanent": permanent}
