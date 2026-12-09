"""Tests for report structuring and PDF generation."""

from types import SimpleNamespace

from app.services.report_service import generate_report_pdf


def test_generate_report_pdf_outputs_valid_pdf_bytes():
    rec = SimpleNamespace(
        title="Sample Recording Analysis",
        reference_code="REF-204",
        original_filename="sample.wav",
        duration_seconds=64.0,
        is_demo=False,
        workspace=SimpleNamespace(mode="unified"),
    )
    report = SimpleNamespace(
        title="Sample Recording Review",
        version=2,
        workspace_mode="unified",
        human_review_status="draft_ai",
        reviewer_notes="Pending supervisor verification.",
        content_json={
            "executive_summary": "Neutral summary of fictional recording.",
            "source_claims": [
                {"claim": "Arrived at 10:15 PM", "speaker_label": "Speaker 2", "start_seconds": 5.2}
            ],
            "ai_interpretations": [
                {"interpretation": "Rain may have reduced visibility.", "uncertainty_note": "Verify weather log."}
            ],
            "topics": [
                {"topic": "Arrival", "summary": "Gate check-in", "start_seconds": 0.0, "end_seconds": 20.0}
            ],
            "chronological_overview": [
                {"time_reference": "10:15 PM", "event_description": "Entered gate", "start_seconds": 5.2}
            ],
            "inconsistencies": [
                {
                    "title": "Vehicle Sighting Difference",
                    "why_differs": "Blue van vs dark sedan mentioned.",
                    "alternative_explanations": ["Different lots", "Vehicle departed"],
                    "references": [
                        {"context_role": "passage_a", "start_seconds": 12.0, "speaker_label": "Speaker 2", "quote_text": "Blue van"},
                        {"context_role": "passage_b", "start_seconds": 40.0, "speaker_label": "Speaker 2", "quote_text": "Dark sedan"},
                    ],
                }
            ],
            "transcript_appendix": [
                {"timestamp": "00:05", "speaker_label": "Speaker 2", "text": "Arrived at 10:15 PM.", "is_edited": False}
            ],
        },
    )

    pdf_bytes = generate_report_pdf(report, rec)
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 1500
