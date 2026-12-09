import type {
  ActionItem,
  AnalysisResult,
  AuditLogItem,
  RecordingDetail,
  RecordingSummary,
  ReportRecord,
  ReviewStatus,
  SearchResponse,
  Speaker,
  SystemStatus,
  TranscriptSegment,
  User,
  Workspace,
} from "../types";

const TOKEN_KEY = "voicebridge_token";
const API_BASE = ((import.meta as any).env?.VITE_API_BASE_URL || "").replace(/\/$/, "");
const apiUrl = (path: string) => `${API_BASE}/api${path}`;

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(init.headers || {});
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(apiUrl(path), { ...init, headers });
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const errBody = await res.json();
      if (typeof errBody.detail === "string") {
        message = errBody.detail;
      } else if (Array.isArray(errBody.detail)) {
        message = errBody.detail.map((d: any) => d.msg || JSON.stringify(d)).join("; ");
      }
    } catch {
      // ignore
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

export const api = {
  login(email: string, password: string) {
    return request<{ access_token: string; token_type: string; user: User }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
  },
  register(email: string, full_name: string, password: string, department: string) {
    return request<{ access_token: string; token_type: string; user: User }>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, full_name, password, department }),
    });
  },
  me() {
    return request<User>("/auth/me");
  },
  requestPasswordResetOtp(email: string) {
    return request<{
      message: string;
      delivery_mode: "smtp_gmail" | "development_preview";
      expires_in_minutes: number;
      dev_otp?: string | null;
    }>("/auth/forgot-password/request-otp", {
      method: "POST",
      body: JSON.stringify({ email }),
    });
  },
  verifyPasswordResetOtp(email: string, otp: string) {
    return request<{ valid: boolean; message: string }>("/auth/forgot-password/verify-otp", {
      method: "POST",
      body: JSON.stringify({ email, otp }),
    });
  },
  resetPasswordWithOtp(email: string, otp: string, new_password: string) {
    return request<{ message: string }>("/auth/forgot-password/reset", {
      method: "POST",
      body: JSON.stringify({ email, otp, new_password }),
    });
  },
  listWorkspaces() {
    return request<Workspace[]>("/workspaces");
  },
  listRecordings() {
    return request<RecordingSummary[]>("/recordings");
  },
  getRecording(id: string) {
    return request<RecordingDetail>(`/recordings/${id}`);
  },
  audioUrl(id: string) {
    const token = getStoredToken();
    return `${apiUrl(`/recordings/${id}/audio`)}${token ? `?token=${encodeURIComponent(token)}` : ""}`;
  },
  uploadRecordingWithProgress(
    formData: FormData,
    onProgress: (pct: number) => void
  ): Promise<RecordingSummary> {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", apiUrl("/recordings/upload"));
      const token = getStoredToken();
      if (token) {
        xhr.setRequestHeader("Authorization", `Bearer ${token}`);
      }
      xhr.upload.onprogress = (ev) => {
        if (ev.lengthComputable) {
          onProgress(Math.round((ev.loaded / ev.total) * 100));
        }
      };
      xhr.onload = () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve(JSON.parse(xhr.responseText));
        } else {
          try {
            const err = JSON.parse(xhr.responseText);
            reject(new Error(err.detail || `Upload failed (${xhr.status})`));
          } catch {
            reject(new Error(`Upload failed (${xhr.status})`));
          }
        }
      };
      xhr.onerror = () => reject(new Error("Network error during upload."));
      xhr.send(formData);
    });
  },
  retryRecording(id: string) {
    return request<RecordingSummary>(`/recordings/${id}/retry`, { method: "POST" });
  },
  reanalyzeRecording(id: string) {
    return request<{ status: string; analysis_id: string }>(`/recordings/${id}/reanalyze`, {
      method: "POST",
    });
  },
  deleteRecording(id: string, permanent = false) {
    return request<{ deleted: boolean }>(`/recordings/${id}?permanent=${permanent}`, {
      method: "DELETE",
    });
  },
  updateSpeaker(recordingId: string, speakerId: string, custom_label: string, role_or_note?: string) {
    return request<Speaker>(`/recordings/${recordingId}/speakers/${speakerId}`, {
      method: "PATCH",
      body: JSON.stringify({ custom_label, role_or_note }),
    });
  },
  updateSegment(recordingId: string, segmentId: string, text: string, speaker_id?: string) {
    return request<TranscriptSegment>(`/recordings/${recordingId}/segments/${segmentId}`, {
      method: "PATCH",
      body: JSON.stringify({ text, speaker_id }),
    });
  },
  getAnalysis(recordingId: string) {
    return request<AnalysisResult>(`/recordings/${recordingId}/analysis`);
  },
  updateAnalysisReview(recordingId: string, human_review_status: ReviewStatus, reviewer_notes?: string) {
    return request<AnalysisResult>(`/recordings/${recordingId}/analysis/review`, {
      method: "PATCH",
      body: JSON.stringify({ human_review_status, reviewer_notes }),
    });
  },
  updateActionItem(itemId: string, patch: Partial<ActionItem>) {
    return request<ActionItem>(`/action-items/${itemId}`, {
      method: "PATCH",
      body: JSON.stringify(patch),
    });
  },
  search(payload: { query: string; recording_id?: string; use_ai?: boolean }) {
    return request<SearchResponse>("/search", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  listReports(recordingId: string) {
    return request<ReportRecord[]>(`/recordings/${recordingId}/reports`);
  },
  updateReport(
    reportId: string,
    payload: {
      title?: string;
      content_json?: Record<string, any>;
      human_review_status?: ReviewStatus;
      reviewer_notes?: string;
      create_new_version?: boolean;
    }
  ) {
    return request<ReportRecord>(`/reports/${reportId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },
  reportPdfUrl(reportId: string) {
    const token = getStoredToken();
    return `${apiUrl(`/reports/${reportId}/pdf`)}${token ? `?token=${encodeURIComponent(token)}` : ""}`;
  },
  getSystemStatus() {
    return request<SystemStatus>("/settings/status");
  },
  updateRetention(recordingId: string, retention_days: number, is_private?: boolean) {
    return request<{ id: string; retention_days: number; is_private: boolean }>(
      `/settings/recordings/${recordingId}/retention`,
      {
        method: "PATCH",
        body: JSON.stringify({ retention_days, is_private }),
      }
    );
  },
  listAuditLogs() {
    return request<AuditLogItem[]>("/settings/audit-logs");
  },
};
