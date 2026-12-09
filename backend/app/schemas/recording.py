"""Recording, speaker, and transcript segment schemas."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class WorkspaceOut(BaseModel):
    id: str
    name: str
    mode: str
    description: str
    created_at: datetime

    model_config = {"from_attributes": True}


class SpeakerOut(BaseModel):
    id: str
    recording_id: str
    default_label: str
    custom_label: Optional[str] = None
    display_label: str
    role_or_note: str = ""

    model_config = {"from_attributes": True}


class SpeakerUpdate(BaseModel):
    custom_label: Optional[str] = Field(default=None, max_length=120)
    role_or_note: Optional[str] = Field(default=None, max_length=200)


class TranscriptSegmentOut(BaseModel):
    id: str
    recording_id: str
    speaker_id: str
    speaker_label: str
    segment_index: int
    start_seconds: float
    end_seconds: float
    text: str
    original_text: str
    is_edited: bool
    chunk_index: int

    model_config = {"from_attributes": True}


class TranscriptSegmentUpdate(BaseModel):
    text: str = Field(..., min_length=1, max_length=10000)
    speaker_id: Optional[str] = None


class RecordingSummaryOut(BaseModel):
    id: str
    workspace_id: str
    workspace_mode: str
    workspace_name: str
    title: str
    reference_code: str
    recorded_date: str
    original_filename: str
    mime_type: str
    file_size_bytes: int
    duration_seconds: float
    sample_rate: Optional[int] = None
    channels: Optional[int] = None
    status: str
    status_detail: str
    error_message: Optional[str] = None
    is_demo: bool
    is_private: bool
    retention_days: int
    created_at: datetime
    updated_at: datetime
    latest_report_status: Optional[str] = None
    latest_report_version: Optional[int] = None
    segment_count: int = 0


class RecordingDetailOut(RecordingSummaryOut):
    authorization_note: str = ""
    speakers: List[SpeakerOut] = []
    segments: List[TranscriptSegmentOut] = []
