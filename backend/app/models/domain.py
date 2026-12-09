"""Relational data model for VOICEBRIDGE (SQLite MVP & PostgreSQL compatible)."""

from datetime import datetime, timezone
import uuid
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(50), nullable=False, default="analyst")
    department: Mapped[str] = mapped_column(String(120), nullable=False, default="General Operations")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class PasswordResetOTP(Base):
    __tablename__ = "password_reset_otps"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    email: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    salt: Mapped[str] = mapped_column(String(64), nullable=False)
    otp_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_used: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class Workspace(Base):
    __tablename__ = "workspaces"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    mode: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # "police" | "meeting"
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    recordings: Mapped[List["Recording"]] = relationship(back_populates="workspace", cascade="all, delete-orphan")


class Recording(Base):
    __tablename__ = "recordings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    workspace_id: Mapped[str] = mapped_column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    uploaded_by: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    reference_code: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    recorded_date: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    authorization_note: Mapped[str] = mapped_column(Text, nullable=False, default="")

    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_path: Mapped[str] = mapped_column(String(500), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    duration_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    sample_rate: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    channels: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    status: Mapped[str] = mapped_column(String(40), nullable=False, default="uploaded", index=True)
    status_detail: Mapped[str] = mapped_column(String(255), nullable=False, default="Uploaded")
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_private: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    retention_days: Mapped[int] = mapped_column(Integer, nullable=False, default=90)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    workspace: Mapped["Workspace"] = relationship(back_populates="recordings")
    speakers: Mapped[List["Speaker"]] = relationship(back_populates="recording", cascade="all, delete-orphan")
    segments: Mapped[List["TranscriptSegment"]] = relationship(
        back_populates="recording",
        cascade="all, delete-orphan",
        order_by="TranscriptSegment.segment_index",
    )
    analyses: Mapped[List["AnalysisResult"]] = relationship(back_populates="recording", cascade="all, delete-orphan")
    findings: Mapped[List["Finding"]] = relationship(back_populates="recording", cascade="all, delete-orphan")
    action_items: Mapped[List["ActionItem"]] = relationship(back_populates="recording", cascade="all, delete-orphan")
    reports: Mapped[List["Report"]] = relationship(
        back_populates="recording",
        cascade="all, delete-orphan",
        order_by="Report.version.desc()",
    )


class Speaker(Base):
    __tablename__ = "speakers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    recording_id: Mapped[str] = mapped_column(String(36), ForeignKey("recordings.id", ondelete="CASCADE"), index=True)
    default_label: Mapped[str] = mapped_column(String(80), nullable=False)
    custom_label: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    role_or_note: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    recording: Mapped["Recording"] = relationship(back_populates="speakers")
    segments: Mapped[List["TranscriptSegment"]] = relationship(back_populates="speaker")

    @property
    def display_label(self) -> str:
        if self.custom_label and self.custom_label.strip():
            return self.custom_label.strip()
        return self.default_label


class TranscriptSegment(Base):
    __tablename__ = "transcript_segments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    recording_id: Mapped[str] = mapped_column(String(36), ForeignKey("recordings.id", ondelete="CASCADE"), index=True)
    speaker_id: Mapped[str] = mapped_column(String(36), ForeignKey("speakers.id", ondelete="CASCADE"), index=True)
    segment_index: Mapped[int] = mapped_column(Integer, nullable=False)
    start_seconds: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    end_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    original_text: Mapped[str] = mapped_column(Text, nullable=False)
    is_edited: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    recording: Mapped["Recording"] = relationship(back_populates="segments")
    speaker: Mapped["Speaker"] = relationship(back_populates="segments")


class AnalysisResult(Base):
    __tablename__ = "analysis_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    recording_id: Mapped[str] = mapped_column(String(36), ForeignKey("recordings.id", ondelete="CASCADE"), index=True)
    workspace_mode: Mapped[str] = mapped_column(String(32), nullable=False)

    executive_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    source_claims_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    ai_interpretations_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    topics_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    unresolved_questions_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    chronological_overview_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    agenda_discussions_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    decisions_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    speaker_contributions_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    uncertainty_indicators_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)

    model_name: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="completed")
    human_review_status: Mapped[str] = mapped_column(String(40), nullable=False, default="draft_ai")
    reviewed_by: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    recording: Mapped["Recording"] = relationship(back_populates="analyses")
    findings: Mapped[List["Finding"]] = relationship(back_populates="analysis", cascade="all, delete-orphan")
    action_items: Mapped[List["ActionItem"]] = relationship(back_populates="analysis", cascade="all, delete-orphan")


class Finding(Base):
    __tablename__ = "findings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    recording_id: Mapped[str] = mapped_column(String(36), ForeignKey("recordings.id", ondelete="CASCADE"), index=True)
    analysis_id: Mapped[str] = mapped_column(String(36), ForeignKey("analysis_results.id", ondelete="CASCADE"), index=True)
    finding_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    why_differs: Mapped[str] = mapped_column(Text, nullable=False, default="")
    alternative_explanations_json: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    uncertainty_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    recording: Mapped["Recording"] = relationship(back_populates="findings")
    analysis: Mapped["AnalysisResult"] = relationship(back_populates="findings")
    source_references: Mapped[List["SourceReference"]] = relationship(
        back_populates="finding",
        cascade="all, delete-orphan",
    )


class SourceReference(Base):
    __tablename__ = "source_references"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    finding_id: Mapped[str] = mapped_column(String(36), ForeignKey("findings.id", ondelete="CASCADE"), index=True)
    transcript_segment_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("transcript_segments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    speaker_label: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    quote_text: Mapped[str] = mapped_column(Text, nullable=False)
    surrounding_context: Mapped[str] = mapped_column(Text, nullable=False, default="")
    start_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    end_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    context_role: Mapped[str] = mapped_column(String(40), nullable=False, default="primary")

    finding: Mapped["Finding"] = relationship(back_populates="source_references")


class ActionItem(Base):
    __tablename__ = "action_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    recording_id: Mapped[str] = mapped_column(String(36), ForeignKey("recordings.id", ondelete="CASCADE"), index=True)
    analysis_id: Mapped[str] = mapped_column(String(36), ForeignKey("analysis_results.id", ondelete="CASCADE"), index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    responsible_party: Mapped[str] = mapped_column(String(200), nullable=False, default="Not explicitly stated")
    deadline: Mapped[str] = mapped_column(String(120), nullable=False, default="Not explicitly stated")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="open")
    source_segment_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("transcript_segments.id", ondelete="SET NULL"),
        nullable=True,
    )
    source_timestamp_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    recording: Mapped["Recording"] = relationship(back_populates="action_items")
    analysis: Mapped["AnalysisResult"] = relationship(back_populates="action_items")


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    recording_id: Mapped[str] = mapped_column(String(36), ForeignKey("recordings.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    workspace_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    content_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    human_review_status: Mapped[str] = mapped_column(String(40), nullable=False, default="draft_ai")
    reviewer_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    reviewed_by: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    recording: Mapped["Recording"] = relationship(back_populates="reports")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    user_email: Mapped[str] = mapped_column(String(255), nullable=False, default="system")
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(60), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(60), nullable=False, default="")
    details_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    ip_address: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)
