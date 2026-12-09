export type WorkspaceMode = string;

export type ReviewStatus = "draft_ai" | "in_review" | "reviewed_approved";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: string;
  department: string;
  is_active: boolean;
  created_at: string;
}

export interface Workspace {
  id: string;
  name: string;
  mode: WorkspaceMode;
  description: string;
  created_at: string;
}

export interface RecordingSummary {
  id: string;
  workspace_id: string;
  workspace_mode: WorkspaceMode;
  workspace_name: string;
  title: string;
  reference_code: string;
  recorded_date: string;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  duration_seconds: number;
  sample_rate?: number | null;
  channels?: number | null;
  status: "uploaded" | "queued" | "chunking" | "transcribing" | "analyzing" | "completed" | "failed";
  status_detail: string;
  error_message?: string | null;
  is_demo: boolean;
  is_private: boolean;
  retention_days: number;
  created_at: string;
  updated_at: string;
  latest_report_status?: ReviewStatus | null;
  latest_report_version?: number | null;
  segment_count: number;
}

export interface Speaker {
  id: string;
  recording_id: string;
  default_label: string;
  custom_label?: string | null;
  display_label: string;
  role_or_note: string;
}

export interface TranscriptSegment {
  id: string;
  recording_id: string;
  speaker_id: string;
  speaker_label: string;
  segment_index: number;
  start_seconds: number;
  end_seconds: number;
  text: string;
  original_text: string;
  is_edited: boolean;
  chunk_index: number;
}

export interface RecordingDetail extends RecordingSummary {
  authorization_note: string;
  speakers: Speaker[];
  segments: TranscriptSegment[];
}

export interface SourceReference {
  id: string;
  transcript_segment_id?: string | null;
  speaker_label: string;
  quote_text: string;
  surrounding_context: string;
  start_seconds: number;
  end_seconds: number;
  context_role: "primary" | "passage_a" | "passage_b" | "supporting";
}

export interface Finding {
  id: string;
  finding_type: string;
  title: string;
  description: string;
  why_differs: string;
  alternative_explanations: string[];
  uncertainty_note: string;
  source_references: SourceReference[];
}

export interface ActionItem {
  id: string;
  description: string;
  responsible_party: string;
  deadline: string;
  status: "open" | "in_progress" | "done";
  source_segment_id?: string | null;
  source_timestamp_seconds?: number | null;
}

export interface SourceClaim {
  claim: string;
  speaker_label: string;
  segment_index: number;
  start_seconds: number;
}

export interface AIInterpretation {
  interpretation: string;
  basis_segment_indices: number[];
  uncertainty_note: string;
}

export interface TopicItem {
  topic: string;
  summary: string;
  start_seconds: number;
  end_seconds: number;
  segment_indices: number[];
}

export interface UnresolvedQuestion {
  question: string;
  context: string;
  segment_indices: number[];
}

export interface ChronologyEntry {
  time_reference: string;
  event_description: string;
  source_segment_index: number;
  start_seconds: number;
}

export interface AgendaDiscussion {
  agenda_item: string;
  discussion_summary: string;
  key_speakers: string[];
  segment_indices: number[];
  start_seconds: number;
}

export interface DecisionItem {
  decision: string;
  context: string;
  segment_index: number;
  start_seconds: number;
}

export interface SpeakerContribution {
  speaker_label: string;
  summary: string;
  segment_indices: number[];
}

export interface UncertaintyIndicator {
  area: string;
  reason: string;
  segment_indices: number[];
}

export interface AnalysisResult {
  id: string;
  recording_id: string;
  workspace_mode: WorkspaceMode;
  executive_summary: string;
  source_claims: SourceClaim[];
  ai_interpretations: AIInterpretation[];
  topics: TopicItem[];
  unresolved_questions: UnresolvedQuestion[];
  chronological_overview: ChronologyEntry[];
  agenda_discussions: AgendaDiscussion[];
  decisions: DecisionItem[];
  speaker_contributions: SpeakerContribution[];
  uncertainty_indicators: UncertaintyIndicator[];
  model_name: string;
  status: string;
  human_review_status: ReviewStatus;
  reviewed_by?: string | null;
  reviewed_at?: string | null;
  created_at: string;
  findings: Finding[];
  action_items: ActionItem[];
}

export interface SearchHit {
  recording_id: string;
  recording_title: string;
  workspace_mode: WorkspaceMode;
  is_demo: boolean;
  segment_id: string;
  segment_index: number;
  speaker_label: string;
  start_seconds: number;
  end_seconds: number;
  text: string;
  relevance_reason: string;
  score: number;
}

export interface SearchResponse {
  query: string;
  mode_used: "gemini_semantic" | "lexical_fallback";
  answer_summary: string;
  notice?: string | null;
  error_detail?: string | null;
  hits: SearchHit[];
}

export interface ReportRecord {
  id: string;
  recording_id: string;
  title: string;
  version: number;
  workspace_mode: WorkspaceMode;
  content_json: Record<string, any>;
  human_review_status: ReviewStatus;
  reviewer_notes: string;
  reviewed_by?: string | null;
  reviewed_at?: string | null;
  created_by?: string | null;
  created_at: string;
  updated_at: string;
}

export interface SystemStatus {
  app_name: string;
  gemini_configured: boolean;
  gemini_model: string;
  smtp_configured?: boolean;
  database_backend: string;
  storage_backend: string;
  encryption_at_rest_enabled: boolean;
  max_upload_size_mb: number;
  audio_chunk_seconds: number;
  audio_overlap_seconds: number;
  default_retention_days: number;
  current_user_role: string;
}

export interface AuditLogItem {
  id: string;
  user_email: string;
  action: string;
  resource_type: string;
  resource_id: string;
  details: Record<string, any>;
  ip_address: string;
  created_at: string;
}
