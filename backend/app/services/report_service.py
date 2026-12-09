"""Editable report structuring, versioning, and institutional PDF generation using ReportLab."""

from io import BytesIO
from typing import Any, Dict, List
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.models.domain import AnalysisResult, Recording, Report, TranscriptSegment

NAVY = colors.HexColor("#0F1E36")
SLATE_BLUE = colors.HexColor("#1D4ED8")
LIGHT_BG = colors.HexColor("#F1F5F9")
BORDER_GRAY = colors.HexColor("#CBD5E1")
AMBER_BG = colors.HexColor("#FEF3C7")
AMBER_TEXT = colors.HexColor("#92400E")
GREEN_BG = colors.HexColor("#DCFCE7")
GREEN_TEXT = colors.HexColor("#166534")
TEXT_DARK = colors.HexColor("#0F172A")
TEXT_MUTED = colors.HexColor("#475569")


def format_timestamp(seconds: float) -> str:
    """Format seconds as MM:SS or HH:MM:SS."""
    total = max(0, int(round(seconds)))
    hrs, rem = divmod(total, 3600)
    mins, secs = divmod(rem, 60)
    if hrs > 0:
        return f"{hrs:02d}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


def build_initial_report_content(
    recording: Recording,
    analysis: AnalysisResult,
    segments: List[TranscriptSegment],
) -> Dict[str, Any]:
    """Assemble editable structured report JSON from persisted analysis and transcript segments."""
    inconsistencies = []
    important_passages = []
    for f in analysis.findings:
        refs = [
            {
                "segment_id": r.transcript_segment_id,
                "speaker_label": r.speaker_label,
                "quote_text": r.quote_text,
                "surrounding_context": r.surrounding_context,
                "start_seconds": r.start_seconds,
                "end_seconds": r.end_seconds,
                "context_role": r.context_role,
            }
            for r in f.source_references
        ]
        if f.finding_type == "inconsistency":
            inconsistencies.append(
                {
                    "title": f.title,
                    "why_differs": f.why_differs or f.description,
                    "alternative_explanations": f.alternative_explanations_json or [],
                    "uncertainty_note": f.uncertainty_note,
                    "references": refs,
                }
            )
        else:
            important_passages.append(
                {
                    "title": f.title,
                    "description": f.description,
                    "references": refs,
                }
            )

    action_items = [
        {
            "description": item.description,
            "responsible_party": item.responsible_party,
            "deadline": item.deadline,
            "status": item.status,
            "timestamp": format_timestamp(item.source_timestamp_seconds or 0.0),
        }
        for item in analysis.action_items
    ]

    transcript_excerpts = [
        {
            "segment_id": seg.id,
            "segment_index": seg.segment_index,
            "timestamp": format_timestamp(seg.start_seconds),
            "end_timestamp": format_timestamp(seg.end_seconds),
            "speaker_label": seg.speaker.display_label if seg.speaker else "Speaker",
            "text": seg.text,
            "is_edited": seg.is_edited,
        }
        for seg in segments
    ]

    return {
        "workspace_mode": recording.workspace.mode,
        "executive_summary": analysis.executive_summary,
        "source_claims": analysis.source_claims_json or [],
        "ai_interpretations": analysis.ai_interpretations_json or [],
        "topics": analysis.topics_json or [],
        "important_passages": important_passages,
        "inconsistencies": inconsistencies,
        "unresolved_questions": analysis.unresolved_questions_json or [],
        "chronological_overview": analysis.chronological_overview_json or [],
        "uncertainty_indicators": analysis.uncertainty_indicators_json or [],
        "agenda_discussions": analysis.agenda_discussions_json or [],
        "decisions": analysis.decisions_json or [],
        "speaker_contributions": analysis.speaker_contributions_json or [],
        "action_items": action_items,
        "additional_notes": "",
        "transcript_appendix": transcript_excerpts,
    }


def _p(text: Any, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(str(text or "")).replace("\n", "<br/>"), style)


def generate_report_pdf(report: Report, recording: Recording) -> bytes:
    """Render an institutional PDF report with transcript references, findings, and review status."""
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=LETTER,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title=report.title,
        author="VOICEBRIDGE",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "VBTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=17,
        leading=21,
        textColor=NAVY,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "VBSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        textColor=TEXT_MUTED,
        spaceAfter=10,
    )
    h2_style = ParagraphStyle(
        "VBH2",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=15,
        textColor=NAVY,
        spaceBefore=12,
        spaceAfter=5,
    )
    body_style = ParagraphStyle(
        "VBBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=13.5,
        textColor=TEXT_DARK,
        spaceAfter=4,
    )
    small_style = ParagraphStyle(
        "VBSmall",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=11.5,
        textColor=TEXT_MUTED,
        spaceAfter=3,
    )
    banner_style = ParagraphStyle(
        "VBBanner",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9,
        leading=12,
        textColor=AMBER_TEXT if report.human_review_status != "reviewed_approved" else GREEN_TEXT,
    )

    content = report.content_json or {}
    story: List[Any] = []

    story.append(_p("VOICEBRIDGE  |  AUDIO ANALYSIS REPORT", subtitle_style))
    story.append(_p(report.title, title_style))
    story.append(HRFlowable(width="100%", thickness=1.5, color=NAVY, spaceAfter=8))

    status_map = {
        "draft_ai": "AI-GENERATED DRAFT — PENDING HUMAN REVIEW (Verify against source timestamps before operational use)",
        "in_review": "UNDER HUMAN REVIEW — NOT YET FINALIZED",
        "reviewed_approved": "HUMAN REVIEWED & APPROVED",
    }
    status_text = status_map.get(report.human_review_status, report.human_review_status.upper())

    banner_tbl = Table([[_p(status_text, banner_style)]], colWidths=[7.2 * inch])
    banner_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), AMBER_BG if report.human_review_status != "reviewed_approved" else GREEN_BG),
                ("BOX", (0, 0), (-1, -1), 0.75, BORDER_GRAY),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(banner_tbl)
    story.append(Spacer(1, 8))

    meta_rows = [
        [_p("<b>Recording Title</b>", small_style), _p(recording.title, small_style),
         _p("<b>Reference Code</b>", small_style), _p(recording.reference_code or "N/A", small_style)],
        [_p("<b>Duration</b>", small_style), _p(format_timestamp(recording.duration_seconds), small_style),
         _p("<b>Report Version</b>", small_style), _p(f"v{report.version}", small_style)],
        [_p("<b>Source File</b>", small_style), _p(recording.original_filename, small_style),
         _p("<b>Review Status</b>", small_style), _p(report.human_review_status.replace("_", " ").title(), small_style)],
    ]
    meta_tbl = Table(meta_rows, colWidths=[1.3 * inch, 2.3 * inch, 1.3 * inch, 2.3 * inch])
    meta_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(meta_tbl)
    story.append(Spacer(1, 8))

    story.append(
        _p(
            "<b>Notice:</b> VOICEBRIDGE does not evaluate truthfulness, guilt, credibility, or legal conclusions. "
            "Potential discrepancies and AI interpretations are surfaced strictly for human review.",
            small_style,
        )
    )

    story.append(_p("1. Executive Summary", h2_style))
    story.append(_p(content.get("executive_summary", "No executive summary available."), body_style))

    source_claims = content.get("source_claims") or []
    ai_interps = content.get("ai_interpretations") or []
    story.append(_p("2. Verifiable Source Claims vs. AI Interpretations", h2_style))
    if source_claims:
        story.append(_p("<b>Explicit Source Claims (Grounded in Recording):</b>", body_style))
        for sc in source_claims:
            ts = format_timestamp(sc.get("start_seconds", 0.0))
            spk = sc.get("speaker_label", "Speaker")
            story.append(_p(f"• [{ts}] <b>{escape(str(spk))}</b>: {escape(str(sc.get('claim', '')))}", body_style))
    if ai_interps:
        story.append(Spacer(1, 4))
        story.append(_p("<b>AI Analytical Interpretations (Draft — Subject to Human Verification):</b>", body_style))
        for interp in ai_interps:
            note = interp.get("uncertainty_note", "")
            txt = interp.get("interpretation", "")
            story.append(_p(f"• {escape(str(txt))} <i>(Note: {escape(str(note))})</i>", body_style))

    topics = content.get("topics") or []
    if topics:
        story.append(_p("3. Key Topics & Discussion Windows", h2_style))
        for t in topics:
            ts_range = f"{format_timestamp(t.get('start_seconds', 0))} - {format_timestamp(t.get('end_seconds', 0))}"
            story.append(_p(f"• <b>{escape(str(t.get('topic', '')))}</b> [{ts_range}]: {escape(str(t.get('summary', '')))}", body_style))

    chronology = content.get("chronological_overview") or []
    if chronology:
        story.append(_p("Chronological Overview", h2_style))
        for ch in chronology:
            ts = format_timestamp(ch.get("start_seconds", 0.0))
            story.append(
                _p(
                    f"• <b>{escape(str(ch.get('time_reference', '')))}</b> (Source [{ts}]): "
                    f"{escape(str(ch.get('event_description', '')))}",
                    body_style,
                )
            )

    important = content.get("important_passages") or []
    if important:
        story.append(_p("Important Speaker-Labelled Passages", h2_style))
        for imp in important:
            story.append(_p(f"<b>{escape(str(imp.get('title', '')))}</b>: {escape(str(imp.get('description', '')))}", body_style))
            for ref in imp.get("references", []):
                ts = format_timestamp(ref.get("start_seconds", 0.0))
                story.append(
                    _p(
                        f"&nbsp;&nbsp;&nbsp;[{ts}] <b>{escape(str(ref.get('speaker_label', '')))}</b>: "
                        f"\"{escape(str(ref.get('quote_text', '')))}\"",
                        small_style,
                    )
                )

    agenda = content.get("agenda_discussions") or []
    if agenda:
        story.append(_p("Key Discussion Points", h2_style))
        for ag in agenda:
            ts = format_timestamp(ag.get("start_seconds", 0.0))
            story.append(_p(f"• <b>{escape(str(ag.get('agenda_item', '')))}</b> [{ts}]: {escape(str(ag.get('discussion_summary', '')))}", body_style))

    decisions = content.get("decisions") or []
    if decisions:
        story.append(_p("Recorded Decisions", h2_style))
        for d in decisions:
            ts = format_timestamp(d.get("start_seconds", 0.0))
            story.append(_p(f"• [{ts}] <b>{escape(str(d.get('decision', '')))}</b> — {escape(str(d.get('context', '')))}", body_style))

    action_items = content.get("action_items") or []
    if action_items:
        story.append(_p("Action Items & Explicitly Stated Ownership", h2_style))
        ai_rows = [[
            _p("<b>Action Item</b>", small_style),
            _p("<b>Responsible Party</b>", small_style),
            _p("<b>Deadline</b>", small_style),
            _p("<b>Timestamp</b>", small_style),
        ]]
        for item in action_items:
            ai_rows.append([
                _p(item.get("description", ""), small_style),
                _p(item.get("responsible_party", "Not explicitly stated"), small_style),
                _p(item.get("deadline", "Not explicitly stated"), small_style),
                _p(item.get("timestamp", "00:00"), small_style),
            ])
        ai_tbl = Table(ai_rows, colWidths=[3.0 * inch, 1.8 * inch, 1.5 * inch, 0.9 * inch])
        ai_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), LIGHT_BG),
                    ("GRID", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(ai_tbl)

    inconsistencies = content.get("inconsistencies") or []
    if inconsistencies:
        story.append(_p("Potential Inconsistencies Requiring Human Review", h2_style))
        for inc in inconsistencies:
            story.append(_p(f"<b>{escape(str(inc.get('title', '')))}</b>", body_style))
            story.append(_p(f"Why statements may differ: {escape(str(inc.get('why_differs', '')))}", body_style))
            for ref in inc.get("references", []):
                ts = format_timestamp(ref.get("start_seconds", 0.0))
                role_lbl = "Passage A" if ref.get("context_role") == "passage_a" else "Passage B"
                story.append(
                    _p(
                        f"&nbsp;&nbsp;• <b>{role_lbl}</b> [{ts}] ({escape(str(ref.get('speaker_label', '')))}): "
                        f"\"{escape(str(ref.get('quote_text', '')))}\"",
                        small_style,
                    )
                )
            alts = inc.get("alternative_explanations") or []
            if alts:
                alt_text = "; ".join(str(a) for a in alts)
                story.append(_p(f"&nbsp;&nbsp;Alternative explanations: {escape(alt_text)}", small_style))
            story.append(Spacer(1, 4))

    unresolved = content.get("unresolved_questions") or []
    if unresolved:
        story.append(_p("Unresolved Questions / Open Matters", h2_style))
        for uq in unresolved:
            story.append(_p(f"• {escape(str(uq.get('question', '')))} — {escape(str(uq.get('context', '')))}", body_style))

    uncertainties = content.get("uncertainty_indicators") or []
    if uncertainties:
        story.append(_p("Uncertainty Indicators", h2_style))
        for unc in uncertainties:
            story.append(_p(f"• <b>{escape(str(unc.get('area', '')))}</b>: {escape(str(unc.get('reason', '')))}", body_style))

    if report.reviewer_notes or content.get("additional_notes"):
        story.append(_p("Human Reviewer Notes & Commentary", h2_style))
        if content.get("additional_notes"):
            story.append(_p(content["additional_notes"], body_style))
        if report.reviewer_notes:
            story.append(_p(f"<b>Reviewer Sign-Off Notes:</b> {escape(report.reviewer_notes)}", body_style))

    transcript_rows = content.get("transcript_appendix") or []
    if transcript_rows:
        story.append(_p("Appendix: Verbatim Timestamped Transcript", h2_style))
        for seg in transcript_rows:
            edited_tag = " [edited]" if seg.get("is_edited") else ""
            story.append(
                _p(
                    f"<b>[{escape(str(seg.get('timestamp', '00:00')))}] {escape(str(seg.get('speaker_label', 'Speaker')))}</b>"
                    f"{edited_tag}: {escape(str(seg.get('text', '')))}",
                    small_style,
                )
            )

    doc.build(story)
    return buf.getvalue()
