"""Speaker label editing and transcript correction routes."""

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session, joinedload

from app.api.deps import client_ip, get_accessible_recording, get_current_user
from app.db.session import get_db
from app.models.domain import SourceReference, Speaker, TranscriptSegment, User
from app.schemas.recording import (
    SpeakerOut,
    SpeakerUpdate,
    TranscriptSegmentOut,
    TranscriptSegmentUpdate,
)
from app.services.audit_service import log_audit_event

router = APIRouter(prefix="/recordings/{recording_id}", tags=["transcripts"])


@router.patch("/speakers/{speaker_id}", response_model=SpeakerOut)
def update_speaker_label(
    recording_id: str,
    speaker_id: str,
    payload: SpeakerUpdate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = get_accessible_recording(recording_id, current_user, db)
    speaker = (
        db.query(Speaker)
        .filter(Speaker.id == speaker_id, Speaker.recording_id == rec.id)
        .first()
    )
    if not speaker:
        raise HTTPException(status_code=404, detail="Speaker not found.")

    if payload.custom_label is not None:
        cleaned = payload.custom_label.strip()
        speaker.custom_label = cleaned if cleaned else None
    if payload.role_or_note is not None:
        speaker.role_or_note = payload.role_or_note.strip()

    db.flush()
    seg_ids = [
        s.id
        for s in db.query(TranscriptSegment.id).filter(TranscriptSegment.speaker_id == speaker.id).all()
    ]
    if seg_ids:
        db.query(SourceReference).filter(SourceReference.transcript_segment_id.in_(seg_ids)).update(
            {"speaker_label": speaker.display_label},
            synchronize_session=False,
        )

    db.commit()
    db.refresh(speaker)

    log_audit_event(
        db,
        action="speaker.update",
        resource_type="speaker",
        resource_id=speaker.id,
        user=current_user,
        details={"recording_id": rec.id, "display_label": speaker.display_label},
        ip_address=client_ip(request),
    )

    return SpeakerOut(
        id=speaker.id,
        recording_id=speaker.recording_id,
        default_label=speaker.default_label,
        custom_label=speaker.custom_label,
        display_label=speaker.display_label,
        role_or_note=speaker.role_or_note,
    )


@router.patch("/segments/{segment_id}", response_model=TranscriptSegmentOut)
def update_transcript_segment(
    recording_id: str,
    segment_id: str,
    payload: TranscriptSegmentUpdate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = get_accessible_recording(recording_id, current_user, db)
    seg = (
        db.query(TranscriptSegment)
        .options(joinedload(TranscriptSegment.speaker))
        .filter(TranscriptSegment.id == segment_id, TranscriptSegment.recording_id == rec.id)
        .first()
    )
    if not seg:
        raise HTTPException(status_code=404, detail="Transcript segment not found.")

    if payload.speaker_id:
        new_spk = (
            db.query(Speaker)
            .filter(Speaker.id == payload.speaker_id, Speaker.recording_id == rec.id)
            .first()
        )
        if not new_spk:
            raise HTTPException(status_code=404, detail="Target speaker not found.")
        seg.speaker_id = new_spk.id

    cleaned_text = payload.text.strip()
    seg.text = cleaned_text
    seg.is_edited = cleaned_text != seg.original_text
    db.commit()
    db.refresh(seg)

    log_audit_event(
        db,
        action="transcript.edit",
        resource_type="transcript_segment",
        resource_id=seg.id,
        user=current_user,
        details={"recording_id": rec.id, "segment_index": seg.segment_index},
        ip_address=client_ip(request),
    )

    return TranscriptSegmentOut(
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
