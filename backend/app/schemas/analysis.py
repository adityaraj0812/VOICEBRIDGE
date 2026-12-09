"""Structured AI analysis schemas (used both for Gemini JSON validation and API responses)."""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


class GeminiTranscriptSegment(BaseModel):
    speaker_label: str = Field(..., min_length=1, max_length=80)
    start_seconds: float = Field(..., ge=0.0)
    end_seconds: float = Field(..., ge=0.0)
    text: str = Field(..., min_length=1)

    @field_validator("end_seconds")
    @classmethod
    def ensure_end_after_start(cls, v: float, info) -> float:
        start = info.data.get("start_seconds", 0.0)
        return max(v, start)


class GeminiChunkTranscriptionResponse(BaseModel):
    segments: List[GeminiTranscriptSegment] = Field(default_factory=list)
    audio_quality_notes: str = ""


class GeminiSourceClaim(BaseModel):
    claim: str = Field(..., min_length=1)
    speaker_label: str = Field(default="Unknown")
    segment_index: int = Field(..., ge=0)
    start_seconds: float = Field(..., ge=0.0)


class GeminiInterpretation(BaseModel):
    interpretation: str = Field(..., min_length=1)
    basis_segment_indices: List[int] = Field(default_factory=list)
    uncertainty_note: str = Field(default="Requires human verification.")


class GeminiTopicItem(BaseModel):
    topic: str = Field(..., min_length=1)
    summary: str = Field(..., min_length=1)
    start_seconds: float = Field(..., ge=0.0)
    end_seconds: float = Field(..., ge=0.0)
    segment_indices: List[int] = Field(default_factory=list)


class GeminiUnresolvedQuestion(BaseModel):
    question: str = Field(..., min_length=1)
    context: str = Field(default="")
    segment_indices: List[int] = Field(default_factory=list)


class GeminiChronologyEntry(BaseModel):
    time_reference: str = Field(..., min_length=1)
    event_description: str = Field(..., min_length=1)
    source_segment_index: int = Field(..., ge=0)
    start_seconds: float = Field(..., ge=0.0)


class GeminiImportantPassage(BaseModel):
    title: str = Field(..., min_length=1)
    reason: str = Field(..., min_length=1)
    segment_index: int = Field(..., ge=0)
    quote_text: str = Field(..., min_length=1)
    start_seconds: float = Field(..., ge=0.0)
    end_seconds: float = Field(..., ge=0.0)


class GeminiInconsistencyPassage(BaseModel):
    segment_index: int = Field(..., ge=0)
    speaker_label: str = Field(...)
    quote_text: str = Field(..., min_length=1)
    surrounding_context: str = Field(default="")
    start_seconds: float = Field(..., ge=0.0)
    end_seconds: float = Field(..., ge=0.0)


class GeminiInconsistencyItem(BaseModel):
    title: str = Field(..., min_length=1)
    why_may_differ: str = Field(..., min_length=1)
    alternative_explanations: List[str] = Field(..., min_length=1)
    passage_a: GeminiInconsistencyPassage
    passage_b: GeminiInconsistencyPassage
    uncertainty_note: str = Field(
        default="Potential discrepancy identified for human review; does not indicate deception or fault."
    )


class GeminiUncertaintyIndicator(BaseModel):
    area: str = Field(..., min_length=1)
    reason: str = Field(..., min_length=1)
    segment_indices: List[int] = Field(default_factory=list)


class GeminiAgendaDiscussion(BaseModel):
    agenda_item: str = Field(..., min_length=1)
    discussion_summary: str = Field(..., min_length=1)
    key_speakers: List[str] = Field(default_factory=list)
    segment_indices: List[int] = Field(default_factory=list)
    start_seconds: float = Field(default=0.0, ge=0.0)


class GeminiDecisionItem(BaseModel):
    decision: str = Field(..., min_length=1)
    context: str = Field(default="")
    segment_index: int = Field(..., ge=0)
    start_seconds: float = Field(..., ge=0.0)


class GeminiSpeakerContribution(BaseModel):
    speaker_label: str = Field(..., min_length=1)
    summary: str = Field(..., min_length=1)
    segment_indices: List[int] = Field(default_factory=list)


class GeminiActionItem(BaseModel):
    description: str = Field(..., min_length=1)
    responsible_party: str = Field(default="Not explicitly stated")
    deadline: str = Field(default="Not explicitly stated")
    segment_index: int = Field(..., ge=0)
    start_seconds: float = Field(..., ge=0.0)


class GeminiStructuredAnalysis(BaseModel):
    executive_summary: str = Field(..., min_length=1)
    source_claims: List[GeminiSourceClaim] = Field(default_factory=list)
    ai_interpretations: List[GeminiInterpretation] = Field(default_factory=list)
    topics: List[GeminiTopicItem] = Field(default_factory=list)
    important_passages: List[GeminiImportantPassage] = Field(default_factory=list)
    unresolved_questions: List[GeminiUnresolvedQuestion] = Field(default_factory=list)
    inconsistencies: List[GeminiInconsistencyItem] = Field(default_factory=list)
    uncertainty_indicators: List[GeminiUncertaintyIndicator] = Field(default_factory=list)
    chronological_overview: List[GeminiChronologyEntry] = Field(default_factory=list)
    agenda_discussions: List[GeminiAgendaDiscussion] = Field(default_factory=list)
    decisions: List[GeminiDecisionItem] = Field(default_factory=list)
    speaker_contributions: List[GeminiSpeakerContribution] = Field(default_factory=list)
    action_items: List[GeminiActionItem] = Field(default_factory=list)


class SourceReferenceOut(BaseModel):
    id: str
    transcript_segment_id: Optional[str] = None
    speaker_label: str
    quote_text: str
    surrounding_context: str
    start_seconds: float
    end_seconds: float
    context_role: str

    model_config = {"from_attributes": True}


class FindingOut(BaseModel):
    id: str
    finding_type: str
    title: str
    description: str
    why_differs: str
    alternative_explanations: List[str] = []
    uncertainty_note: str
    source_references: List[SourceReferenceOut] = []


class ActionItemOut(BaseModel):
    id: str
    description: str
    responsible_party: str
    deadline: str
    status: str
    source_segment_id: Optional[str] = None
    source_timestamp_seconds: Optional[float] = None

    model_config = {"from_attributes": True}


class ActionItemUpdate(BaseModel):
    status: Optional[Literal["open", "in_progress", "done"]] = None
    description: Optional[str] = None
    responsible_party: Optional[str] = None
    deadline: Optional[str] = None


class AnalysisOut(BaseModel):
    id: str
    recording_id: str
    workspace_mode: str
    executive_summary: str
    source_claims: list
    ai_interpretations: list
    topics: list
    unresolved_questions: list
    chronological_overview: list
    agenda_discussions: list
    decisions: list
    speaker_contributions: list
    uncertainty_indicators: list
    model_name: str
    status: str
    human_review_status: str
    reviewed_by: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    created_at: datetime
    findings: List[FindingOut] = []
    action_items: List[ActionItemOut] = []


class ReviewStatusUpdate(BaseModel):
    human_review_status: Literal["draft_ai", "in_review", "reviewed_approved"]
    reviewer_notes: Optional[str] = None
