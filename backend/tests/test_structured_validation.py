"""Tests for strict Pydantic validation of Gemini structured JSON responses."""

import pytest

from unittest.mock import patch

from app.schemas.analysis import (
    GeminiChunkTranscriptionResponse,
    GeminiStructuredAnalysis,
)
from app.services.gemini_service import (
    GeminiConfigurationError,
    GeminiProcessingError,
    GeminiService,
)
from app.services.search_service import execute_search
from app.db.session import SessionLocal
from app.main import init_db_and_seed


def test_structured_transcription_schema_validates_and_fixes_end_time():
    svc = GeminiService()
    raw = """```json
    {
      "segments": [
        {"speaker_label": "Speaker 1", "start_seconds": 4.5, "end_seconds": 3.0, "text": "Testing audio."}
      ],
      "audio_quality_notes": "Clear"
    }
    ```"""
    parsed = svc._validate_response(raw, GeminiChunkTranscriptionResponse)
    assert len(parsed.segments) == 1
    assert parsed.segments[0].end_seconds == 4.5


def test_structured_analysis_rejects_malformed_inconsistency():
    svc = GeminiService()
    bad_json = '{"executive_summary": "Summary", "inconsistencies": [{"title": "Missing passages"}]}'
    with pytest.raises(Exception):
        svc._validate_response(bad_json, GeminiStructuredAnalysis)


def test_structured_analysis_validates_meeting_action_items():
    payload = {
        "executive_summary": "Board approved security roadmap.",
        "source_claims": [
            {"claim": "Encryption audit completed.", "speaker_label": "Speaker 2", "segment_index": 1, "start_seconds": 12.0}
        ],
        "ai_interpretations": [
            {"interpretation": "Migration depends on KMS rollout.", "basis_segment_indices": [1, 2], "uncertainty_note": "Verify timeline."}
        ],
        "action_items": [
            {
                "description": "Publish key-rotation policy",
                "responsible_party": "Not explicitly stated",
                "deadline": "Not explicitly stated",
                "segment_index": 3,
                "start_seconds": 28.0,
            }
        ],
    }
    parsed = GeminiStructuredAnalysis.model_validate(payload)
    assert parsed.action_items[0].responsible_party == "Not explicitly stated"
    assert parsed.action_items[0].deadline == "Not explicitly stated"


def test_gemini_404_fails_fast_without_retries():
    svc = GeminiService()
    calls = {"count": 0}

    class Fake404(Exception):
        code = 404

    def _fn():
        calls["count"] += 1
        raise Fake404("models/gemini-2.5-flash is no longer available")

    with pytest.raises(GeminiProcessingError) as exc_info:
        svc._with_retry(_fn, "test_404")

    assert calls["count"] == 1
    assert "404" in str(exc_info.value)


def test_gemini_transient_429_retries_then_succeeds():
    svc = GeminiService()
    calls = {"count": 0}

    class Fake429(Exception):
        code = 429

    def _fn():
        calls["count"] += 1
        if calls["count"] < 2:
            raise Fake429("RESOURCE_EXHAUSTED")
        return "ok"

    with patch("app.services.gemini_service.time.sleep", return_value=None):
        assert svc._with_retry(_fn, "test_429") == "ok"
    assert calls["count"] == 2


def test_search_preserves_keyword_fallback_and_surfaces_gemini_error():
    from app.models.domain import Recording, Speaker, TranscriptSegment, Workspace

    init_db_and_seed()
    db = SessionLocal()
    rec_id = None
    try:
        unified_ws = db.query(Workspace).filter(Workspace.mode == "unified").one()
        rec = Recording(
            workspace_id=unified_ws.id,
            title="Fallback Test Recording",
            original_filename="fallback.wav",
            stored_path="audio/uploads/fallback.wav",
            mime_type="audio/wav",
            file_size_bytes=1024,
            duration_seconds=5.0,
            status="completed",
        )
        db.add(rec)
        db.flush()
        rec_id = rec.id
        spk = Speaker(recording_id=rec.id, default_label="Speaker 1")
        db.add(spk)
        db.flush()
        db.add(
            TranscriptSegment(
                recording_id=rec.id,
                speaker_id=spk.id,
                segment_index=0,
                start_seconds=0.0,
                end_seconds=3.0,
                text="Observed a blue utility van outside gate two.",
                original_text="Observed a blue utility van outside gate two.",
                chunk_index=0,
            )
        )
        db.commit()

        with patch(
            "app.services.search_service.GeminiService.semantic_search",
            side_effect=GeminiProcessingError("Gemini model not found (404)"),
        ), patch("app.core.config.Settings.is_gemini_configured", True):
            res = execute_search(
                db=db,
                query="blue utility van",
                recording_id=rec.id,
                use_ai=True,
            )
            assert res.mode_used == "lexical_fallback"
            assert res.error_detail is not None
            assert "404" in res.error_detail
            assert len(res.hits) >= 1
    finally:
        if rec_id:
            rec_obj = db.query(Recording).filter(Recording.id == rec_id).first()
            if rec_obj:
                db.delete(rec_obj)
                db.commit()
        db.close()
