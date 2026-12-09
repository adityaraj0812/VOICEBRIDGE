"""Background audio processing pipeline: chunk -> transcribe -> merge -> analyze -> initial draft report."""

from pathlib import Path
import shutil
from typing import Dict, List

from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.logging import logger
from app.core.storage import get_storage_provider
from app.db.session import SessionLocal
from app.models.domain import (
    ActionItem,
    AnalysisResult,
    Finding,
    Recording,
    Report,
    SourceReference,
    Speaker,
    TranscriptSegment,
)
from app.schemas.analysis import GeminiStructuredAnalysis
from app.services.audio_processor import prepare_audio_chunks
from app.services.gemini_service import (
    GeminiConfigurationError,
    GeminiProcessingError,
    GeminiService,
)
from app.services.report_service import build_initial_report_content
from app.services.transcript_processor import RawChunkSegment, merge_chunk_segments


def persist_analysis_and_draft_report(
    db: Session,
    recording: Recording,
    structured: GeminiStructuredAnalysis,
    segments: List[TranscriptSegment],
    model_name: str,
) -> AnalysisResult:
    """Persist validated GeminiStructuredAnalysis, linked SourceReferences, ActionItems, and Draft Report v1."""
    db.query(ActionItem).filter(ActionItem.recording_id == recording.id).delete()
    db.query(Finding).filter(Finding.recording_id == recording.id).delete()
    db.query(AnalysisResult).filter(AnalysisResult.recording_id == recording.id).delete()
    db.flush()

    seg_by_index: Dict[int, TranscriptSegment] = {s.segment_index: s for s in segments}

    analysis = AnalysisResult(
        recording_id=recording.id,
        workspace_mode=recording.workspace.mode,
        executive_summary=structured.executive_summary,
        source_claims_json=[c.model_dump() for c in structured.source_claims],
        ai_interpretations_json=[i.model_dump() for i in structured.ai_interpretations],
        topics_json=[t.model_dump() for t in structured.topics],
        unresolved_questions_json=[q.model_dump() for q in structured.unresolved_questions],
        chronological_overview_json=[c.model_dump() for c in structured.chronological_overview],
        agenda_discussions_json=[a.model_dump() for a in structured.agenda_discussions],
        decisions_json=[d.model_dump() for d in structured.decisions],
        speaker_contributions_json=[sc.model_dump() for sc in structured.speaker_contributions],
        uncertainty_indicators_json=[u.model_dump() for u in structured.uncertainty_indicators],
        model_name=model_name,
        status="completed",
        human_review_status="draft_ai",
    )
    db.add(analysis)
    db.flush()

    def _seg_ref(idx: int) -> TranscriptSegment | None:
        return seg_by_index.get(idx)

    for imp in structured.important_passages:
        finding = Finding(
            recording_id=recording.id,
            analysis_id=analysis.id,
            finding_type="important_statement",
            title=imp.title,
            description=imp.reason,
            why_differs="",
            alternative_explanations_json=[],
            uncertainty_note="",
        )
        db.add(finding)
        db.flush()
        seg = _seg_ref(imp.segment_index)
        db.add(
            SourceReference(
                finding_id=finding.id,
                transcript_segment_id=seg.id if seg else None,
                speaker_label=(seg.speaker.display_label if seg and seg.speaker else "Speaker"),
                quote_text=imp.quote_text,
                surrounding_context=seg.text if seg else "",
                start_seconds=seg.start_seconds if seg else imp.start_seconds,
                end_seconds=seg.end_seconds if seg else imp.end_seconds,
                context_role="primary",
            )
        )

    for inc in structured.inconsistencies:
        finding = Finding(
            recording_id=recording.id,
            analysis_id=analysis.id,
            finding_type="inconsistency",
            title=inc.title,
            description=inc.why_may_differ,
            why_differs=inc.why_may_differ,
            alternative_explanations_json=inc.alternative_explanations,
            uncertainty_note=inc.uncertainty_note,
        )
        db.add(finding)
        db.flush()

        for role, passage in [("passage_a", inc.passage_a), ("passage_b", inc.passage_b)]:
            seg = _seg_ref(passage.segment_index)
            db.add(
                SourceReference(
                    finding_id=finding.id,
                    transcript_segment_id=seg.id if seg else None,
                    speaker_label=(
                        seg.speaker.display_label
                        if seg and seg.speaker
                        else passage.speaker_label
                    ),
                    quote_text=passage.quote_text,
                    surrounding_context=passage.surrounding_context or (seg.text if seg else ""),
                    start_seconds=seg.start_seconds if seg else passage.start_seconds,
                    end_seconds=seg.end_seconds if seg else passage.end_seconds,
                    context_role=role,
                )
            )

    for item in structured.action_items:
        seg = _seg_ref(item.segment_index)
        db.add(
            ActionItem(
                recording_id=recording.id,
                analysis_id=analysis.id,
                description=item.description,
                responsible_party=item.responsible_party or "Not explicitly stated",
                deadline=item.deadline or "Not explicitly stated",
                status="open",
                source_segment_id=seg.id if seg else None,
                source_timestamp_seconds=seg.start_seconds if seg else item.start_seconds,
            )
        )

    db.flush()
    db.refresh(analysis)
    analysis = (
        db.query(AnalysisResult)
        .options(
            joinedload(AnalysisResult.findings).joinedload(Finding.source_references),
            joinedload(AnalysisResult.action_items),
        )
        .filter(AnalysisResult.id == analysis.id)
        .one()
    )

    existing_versions = db.query(Report).filter(Report.recording_id == recording.id).count()
    report_content = build_initial_report_content(recording, analysis, segments)
    report = Report(
        recording_id=recording.id,
        title=f"{recording.title} — Analysis Report",
        version=existing_versions + 1,
        workspace_mode=recording.workspace.mode,
        content_json=report_content,
        human_review_status="draft_ai",
        reviewer_notes="",
        created_by=recording.uploaded_by,
    )
    db.add(report)
    db.commit()
    return analysis


def process_recording_pipeline(recording_id: str) -> None:
    """Run full chunked transcription and structured Gemini analysis for a recording."""
    db = SessionLocal()
    settings = get_settings()
    storage = get_storage_provider()
    temp_work_dir: Path | None = None

    try:
        recording = (
            db.query(Recording)
            .options(joinedload(Recording.workspace))
            .filter(Recording.id == recording_id)
            .first()
        )
        if not recording or recording.is_deleted:
            return

        if not settings.is_gemini_configured:
            recording.status = "failed"
            recording.status_detail = "Gemini API configuration required"
            recording.error_message = (
                "GEMINI_API_KEY is not configured on the backend. Add GEMINI_API_KEY to backend/.env "
                "and click Retry Processing to transcribe and analyze this recording with Google Gemini."
            )
            db.commit()
            return

        gemini = GeminiService()
        audio_path = storage.resolve_local_path(recording.stored_path)

        recording.status = "chunking"
        recording.status_detail = "Preparing overlapping audio segments..."
        recording.error_message = None
        db.commit()

        temp_work_dir = settings.storage_root / "tmp_chunks" / recording.id
        chunks = prepare_audio_chunks(
            source_path=audio_path,
            mime_type=recording.mime_type,
            duration_seconds=recording.duration_seconds,
            work_dir=temp_work_dir,
            chunk_seconds=settings.AUDIO_CHUNK_SECONDS,
            overlap_seconds=settings.AUDIO_OVERLAP_SECONDS,
        )

        raw_segments: List[RawChunkSegment] = []
        for chunk in chunks:
            recording.status = "transcribing"
            recording.status_detail = f"Transcribing chunk {chunk.chunk_index + 1} of {len(chunks)} via Gemini..."
            db.commit()

            chunk_dur = max(1.0, chunk.end_offset_seconds - chunk.start_offset_seconds)
            resp = gemini.transcribe_audio_chunk(
                audio_path=chunk.file_path,
                mime_type=chunk.mime_type,
                chunk_index=chunk.chunk_index,
                chunk_duration_seconds=chunk_dur,
            )
            for seg in resp.segments:
                raw_segments.append(
                    RawChunkSegment(
                        chunk_index=chunk.chunk_index,
                        chunk_offset_seconds=chunk.start_offset_seconds,
                        local_start_seconds=seg.start_seconds,
                        local_end_seconds=seg.end_seconds,
                        speaker_label=seg.speaker_label,
                        text=seg.text,
                    )
                )

        merged_segments = merge_chunk_segments(
            raw_segments=raw_segments,
            total_duration_seconds=recording.duration_seconds,
            overlap_seconds=float(settings.AUDIO_OVERLAP_SECONDS),
        )
        if not merged_segments:
            raise GeminiProcessingError("Transcription produced no speech segments from this recording.")

        db.query(TranscriptSegment).filter(TranscriptSegment.recording_id == recording.id).delete()
        db.query(Speaker).filter(Speaker.recording_id == recording.id).delete()
        db.flush()

        speakers_by_label: Dict[str, Speaker] = {}
        persisted_segments: List[TranscriptSegment] = []
        for m in merged_segments:
            spk = speakers_by_label.get(m.speaker_label)
            if spk is None:
                spk = Speaker(
                    recording_id=recording.id,
                    default_label=m.speaker_label,
                    custom_label=None,
                )
                db.add(spk)
                db.flush()
                speakers_by_label[m.speaker_label] = spk

            seg_row = TranscriptSegment(
                recording_id=recording.id,
                speaker_id=spk.id,
                segment_index=m.segment_index,
                start_seconds=m.start_seconds,
                end_seconds=m.end_seconds,
                text=m.text,
                original_text=m.text,
                is_edited=False,
                chunk_index=m.chunk_index,
            )
            db.add(seg_row)
            persisted_segments.append(seg_row)

        db.flush()
        for s in persisted_segments:
            db.refresh(s)

        recording.status = "analyzing"
        recording.status_detail = "Running structured audio analysis via Gemini..."
        db.commit()

        analysis_payload = [
            {
                "segment_index": s.segment_index,
                "start_seconds": s.start_seconds,
                "end_seconds": s.end_seconds,
                "speaker_label": s.speaker.display_label if s.speaker else "Speaker",
                "text": s.text,
            }
            for s in persisted_segments
        ]
        structured = gemini.analyze_transcript(
            workspace_mode=recording.workspace.mode,
            recording_title=recording.title,
            segments_payload=analysis_payload,
        )

        persist_analysis_and_draft_report(
            db=db,
            recording=recording,
            structured=structured,
            segments=persisted_segments,
            model_name=settings.GEMINI_MODEL,
        )

        recording.status = "completed"
        recording.status_detail = "Transcription, structured analysis, and draft report ready"
        recording.error_message = None
        db.commit()
        logger.info("Successfully processed recording %s (%d segments)", recording.id, len(persisted_segments))

    except (GeminiConfigurationError, GeminiProcessingError, Exception) as exc:
        logger.exception("Pipeline failed for recording %s: %s", recording_id, exc)
        db.rollback()
        rec = db.query(Recording).filter(Recording.id == recording_id).first()
        if rec:
            rec.status = "failed"
            rec.status_detail = (
                "Gemini API configuration required"
                if isinstance(exc, GeminiConfigurationError)
                else "Processing failed"
            )
            rec.error_message = str(exc)
            db.commit()
    finally:
        if temp_work_dir and temp_work_dir.exists():
            shutil.rmtree(temp_work_dir, ignore_errors=True)
        db.close()
