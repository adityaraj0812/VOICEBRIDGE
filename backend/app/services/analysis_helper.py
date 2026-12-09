"""Helper for re-running structured Gemini analysis on an existing (possibly edited) transcript."""

from fastapi import HTTPException
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.models.domain import AnalysisResult, Recording, TranscriptSegment
from app.services.gemini_service import (
    GeminiConfigurationError,
    GeminiProcessingError,
    GeminiService,
)
from app.services.pipeline import persist_analysis_and_draft_report


def reanalyze_existing_transcript(db: Session, recording: Recording) -> AnalysisResult:
    settings = get_settings()
    if not settings.is_gemini_configured:
        raise HTTPException(
            status_code=503,
            detail="GEMINI_API_KEY is not configured on the backend. Configure GEMINI_API_KEY in backend/.env to run Gemini analysis.",
        )

    segments = (
        db.query(TranscriptSegment)
        .options(joinedload(TranscriptSegment.speaker))
        .filter(TranscriptSegment.recording_id == recording.id)
        .order_by(TranscriptSegment.segment_index.asc())
        .all()
    )
    if not segments:
        raise HTTPException(status_code=400, detail="Recording has no transcript segments to analyze.")

    payload = [
        {
            "segment_index": s.segment_index,
            "start_seconds": s.start_seconds,
            "end_seconds": s.end_seconds,
            "speaker_label": s.speaker.display_label if s.speaker else "Speaker",
            "text": s.text,
        }
        for s in segments
    ]

    try:
        structured = GeminiService().analyze_transcript(
            workspace_mode=recording.workspace.mode,
            recording_title=recording.title,
            segments_payload=payload,
        )
    except GeminiConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except GeminiProcessingError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return persist_analysis_and_draft_report(
        db=db,
        recording=recording,
        structured=structured,
        segments=segments,
        model_name=settings.GEMINI_MODEL,
    )
