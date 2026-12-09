"""Natural-language search request and response schemas."""

from typing import List, Optional

from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=500)
    recording_id: Optional[str] = None
    workspace_mode: Optional[str] = None
    use_ai: bool = True


class GeminiSearchMatch(BaseModel):
    segment_index: int = Field(..., ge=0)
    relevance_reason: str = Field(..., min_length=1)


class GeminiSearchResponse(BaseModel):
    answer_summary: str = Field(default="")
    matches: List[GeminiSearchMatch] = Field(default_factory=list)


class SearchHitOut(BaseModel):
    recording_id: str
    recording_title: str
    workspace_mode: str
    is_demo: bool
    segment_id: str
    segment_index: int
    speaker_label: str
    start_seconds: float
    end_seconds: float
    text: str
    relevance_reason: str
    score: float


class SearchResponseOut(BaseModel):
    query: str
    mode_used: str  # "gemini_semantic" | "lexical_fallback"
    answer_summary: str
    notice: Optional[str] = None
    error_detail: Optional[str] = None
    hits: List[SearchHitOut] = Field(default_factory=list)
