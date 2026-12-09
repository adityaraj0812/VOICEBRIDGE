import React, { useEffect, useState } from "react";
import { FileText, FolderOpen, Plus, RefreshCw, Trash2 } from "lucide-react";
import { api } from "../api/client";
import { ConfirmDialog } from "../components/ConfirmDialog";
import type { AppRoute } from "../components/Layout";
import {
  ProcessingStatusBadge,
  ReviewStatusBadge,
} from "../components/StatusBadge";
import type { RecordingSummary } from "../types";
import { formatDate, formatTimestamp } from "../utils/format";

interface DashboardPageProps {
  onNavigate: (r: AppRoute) => void;
}

export const DashboardPage: React.FC<DashboardPageProps> = ({ onNavigate }) => {
  const [recordings, setRecordings] = useState<RecordingSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<RecordingSummary | null>(null);

  const loadRecordings = async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await api.listRecordings();
      setRecordings(list);
    } catch (err: any) {
      setError(err.message || "Failed to load recordings.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    document.title = "Dashboard | VOICEBRIDGE";
    loadRecordings();
  }, []);

  const handleDeleteConfirm = async () => {
    if (!deleteTarget) return;
    try {
      await api.deleteRecording(deleteTarget.id, false);
      setDeleteTarget(null);
      await loadRecordings();
    } catch (err: any) {
      setError(err.message || "Delete failed.");
      setDeleteTarget(null);
    }
  };

  const completedCount = recordings.filter((r) => r.status === "completed").length;
  const pendingReviewCount = recordings.filter(
    (r) => r.status === "completed" && r.latest_report_status !== "reviewed_approved"
  ).length;

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 id="main-heading" tabIndex={-1} className="text-2xl font-bold text-[#0F1E36]">
            Recordings & Analysis Dashboard
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Inspect timestamped transcripts, verify AI draft analyses, and export structured PDF reports.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={loadRecordings}
            className="inline-flex items-center gap-1.5 rounded border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Refresh
          </button>
          <button
            type="button"
            onClick={() => onNavigate({ name: "upload" })}
            className="inline-flex items-center gap-1.5 rounded bg-[#1D4ED8] px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800"
          >
            <Plus className="h-4 w-4" aria-hidden="true" />
            Upload Recording
          </button>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <div className="rounded-lg border border-slate-200 bg-white p-4 shadow-xs">
          <p className="text-xs font-medium text-slate-500">Accessible Recordings</p>
          <p className="mt-1 text-2xl font-bold text-[#0F1E36] tabular-nums">{recordings.length}</p>
        </div>
        <div className="rounded-lg border border-slate-200 bg-white p-4 shadow-xs">
          <p className="text-xs font-medium text-slate-500">Completed Analyses</p>
          <p className="mt-1 text-2xl font-bold text-emerald-700 tabular-nums">{completedCount}</p>
        </div>
        <div className="rounded-lg border border-slate-200 bg-white p-4 shadow-xs">
          <p className="text-xs font-medium text-slate-500">Pending Human Review</p>
          <p className="mt-1 text-2xl font-bold text-amber-800 tabular-nums">{pendingReviewCount}</p>
        </div>
      </div>

      {error && (
        <div role="alert" className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-800">
          {error}
        </div>
      )}

      <div className="rounded-lg border border-slate-200 bg-white shadow-xs">
        {loading ? (
          <div className="p-10 text-center text-sm text-slate-500">Loading recordings...</div>
        ) : recordings.length === 0 ? (
          <div className="p-10 text-center">
            <p className="text-sm font-medium text-slate-700">No recordings found yet.</p>
            <p className="mt-1 text-xs text-slate-500">
              Upload an MP3, WAV, or M4A recording to transcribe and analyze with Google Gemini.
            </p>
          </div>
        ) : (
          <div
            tabIndex={0}
            role="region"
            aria-labelledby="recordings-table-caption"
            className="max-h-[540px] overflow-auto"
          >
            <table className="w-full border-collapse text-left text-sm">
              <caption id="recordings-table-caption" className="visually-hidden">
                Recording history with processing status, duration, creation date, and report review status
              </caption>
              <thead className="sticky top-0 z-10 border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase tracking-wider text-slate-600">
                <tr>
                  <th scope="col" className="px-4 py-3">Recording & Reference</th>
                  <th scope="col" className="px-4 py-3">Processing</th>
                  <th scope="col" className="px-4 py-3">Duration</th>
                  <th scope="col" className="px-4 py-3">Created</th>
                  <th scope="col" className="px-4 py-3">Report Status</th>
                  <th scope="col" className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {recordings.map((rec) => (
                  <tr key={rec.id} className="hover:bg-slate-50/80">
                    <th scope="row" className="px-4 py-3 font-normal">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-semibold text-[#0F1E36]">{rec.title}</span>
                      </div>
                      <p className="mt-0.5 text-xs text-slate-500">
                        {rec.reference_code ? `${rec.reference_code} • ` : ""}
                        {rec.original_filename}
                      </p>
                    </th>
                    <td className="px-4 py-3">
                      <ProcessingStatusBadge status={rec.status} />
                    </td>
                    <td className="px-4 py-3 font-medium text-slate-700 tabular-nums">
                      {formatTimestamp(rec.duration_seconds)}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">
                      {formatDate(rec.created_at)}
                    </td>
                    <td className="px-4 py-3">
                      {rec.latest_report_status ? (
                        <ReviewStatusBadge status={rec.latest_report_status} />
                      ) : (
                        <span className="text-xs text-slate-400">Pending</span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() =>
                            onNavigate({ name: "analysis", recordingId: rec.id })
                          }
                          className="inline-flex items-center gap-1 rounded bg-[#0F1E36] px-2.5 py-1.5 text-xs font-medium text-white hover:bg-[#172e52]"
                        >
                          <FolderOpen className="h-3.5 w-3.5" aria-hidden="true" />
                          Open
                        </button>
                        {rec.latest_report_status && (
                          <button
                            type="button"
                            onClick={() =>
                              onNavigate({ name: "reports", recordingId: rec.id })
                            }
                            aria-label={`Open report for ${rec.title}`}
                            className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                          >
                            <FileText className="h-3.5 w-3.5" aria-hidden="true" />
                            Report
                          </button>
                        )}
                        <button
                          type="button"
                          aria-label={`Delete ${rec.title}`}
                          onClick={() => setDeleteTarget(rec)}
                          className="rounded border border-slate-200 p-1.5 text-slate-500 hover:border-red-200 hover:bg-red-50 hover:text-red-700"
                        >
                          <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Recording?"
        message={`Remove "${deleteTarget?.title ?? ""}" from your workspace? Access and deletion events are recorded in the audit log.`}
        confirmLabel="Delete Recording"
        destructive
        onCancel={() => setDeleteTarget(null)}
        onConfirm={handleDeleteConfirm}
      />
    </div>
  );
};
