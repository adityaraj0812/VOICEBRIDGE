import React, { useEffect, useState } from "react";
import { Download, FilePlus2, Save } from "lucide-react";
import { api } from "../api/client";
import { ReviewStatusBadge } from "../components/StatusBadge";
import type { RecordingSummary, ReportRecord, ReviewStatus } from "../types";

interface ReportEditorPageProps {
  initialRecordingId?: string;
}

export const ReportEditorPage: React.FC<ReportEditorPageProps> = ({ initialRecordingId }) => {
  const [recordings, setRecordings] = useState<RecordingSummary[]>([]);
  const [selectedRecId, setSelectedRecId] = useState<string>(initialRecordingId || "");
  const [reports, setReports] = useState<ReportRecord[]>([]);
  const [activeReport, setActiveReport] = useState<ReportRecord | null>(null);

  const [title, setTitle] = useState("");
  const [execSummary, setExecSummary] = useState("");
  const [additionalNotes, setAdditionalNotes] = useState("");
  const [reviewerNotes, setReviewerNotes] = useState("");
  const [reviewStatus, setReviewStatus] = useState<ReviewStatus>("draft_ai");

  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    document.title = "Report Editor & PDF | VOICEBRIDGE";
    api.listRecordings().then((list) => {
      const completed = list.filter((r) => r.status === "completed");
      setRecordings(completed);
      if (!selectedRecId && completed.length > 0) {
        setSelectedRecId(completed[0].id);
      }
    });
  }, []);

  const loadReports = async (recId: string) => {
    if (!recId) return;
    setError(null);
    try {
      const list = await api.listReports(recId);
      setReports(list);
      if (list.length > 0) {
        selectReport(list[0]);
      } else {
        setActiveReport(null);
      }
    } catch (err: any) {
      setError(err.message || "Failed to load reports.");
    }
  };

  const selectReport = (rep: ReportRecord) => {
    setActiveReport(rep);
    setTitle(rep.title);
    setExecSummary(rep.content_json?.executive_summary || "");
    setAdditionalNotes(rep.content_json?.additional_notes || "");
    setReviewerNotes(rep.reviewer_notes || "");
    setReviewStatus(rep.human_review_status);
    setFeedback(null);
  };

  useEffect(() => {
    if (selectedRecId) {
      loadReports(selectedRecId);
    }
  }, [selectedRecId]);

  const handleSave = async (createNewVersion: boolean) => {
    if (!activeReport) return;
    setSaving(true);
    setFeedback(null);
    setError(null);
    try {
      const updatedContent = {
        ...activeReport.content_json,
        executive_summary: execSummary,
        additional_notes: additionalNotes,
      };
      const saved = await api.updateReport(activeReport.id, {
        title,
        content_json: updatedContent,
        human_review_status: reviewStatus,
        reviewer_notes: reviewerNotes,
        create_new_version: createNewVersion,
      });
      await loadReports(selectedRecId);
      selectReport(saved);
      setFeedback(
        createNewVersion
          ? `Saved new report version v${saved.version}.`
          : `Updated report v${saved.version}.`
      );
    } catch (err: any) {
      setError(err.message || "Failed to save report.");
    } finally {
      setSaving(false);
    }
  };

  const selectedRec = recordings.find((r) => r.id === selectedRecId);

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 id="main-heading" tabIndex={-1} className="text-2xl font-bold text-[#0F1E36]">
            Report Editor & PDF Export
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Review AI-drafted reports, edit executive summaries and reviewer commentary, maintain versions, and export official PDFs.
          </p>
        </div>

        {activeReport && (
          <a
            href={api.reportPdfUrl(activeReport.id)}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-2 rounded bg-[#0F1E36] px-4 py-2 text-sm font-semibold text-white hover:bg-[#172e52]"
          >
            <Download className="h-4 w-4" aria-hidden="true" />
            Download PDF (v{activeReport.version})
          </a>
        )}
      </div>

      <div className="grid gap-4 rounded-lg border border-slate-200 bg-white p-4 shadow-xs sm:grid-cols-2">
        <div>
          <label htmlFor="report-recording-select" className="block text-xs font-medium text-slate-700">
            Select Processed Recording
          </label>
          <select
            id="report-recording-select"
            value={selectedRecId}
            onChange={(e) => setSelectedRecId(e.target.value)}
            className="mt-1 w-full rounded border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            {recordings.map((r) => (
              <option key={r.id} value={r.id}>
                {r.title}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="report-version-select" className="block text-xs font-medium text-slate-700">
            Report Version
          </label>
          <select
            id="report-version-select"
            value={activeReport?.id || ""}
            onChange={(e) => {
              const found = reports.find((rep) => rep.id === e.target.value);
              if (found) selectReport(found);
            }}
            className="mt-1 w-full rounded border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            {reports.map((rep) => (
              <option key={rep.id} value={rep.id}>
                v{rep.version} — {rep.human_review_status.replace("_", " ")}
              </option>
            ))}
          </select>
        </div>
      </div>

      {error && (
        <div role="alert" className="rounded border border-red-200 bg-red-50 p-3 text-xs text-red-800">
          {error}
        </div>
      )}

      {feedback && (
        <div role="status" className="rounded border border-emerald-200 bg-emerald-50 p-3 text-xs font-medium text-emerald-800">
          {feedback}
        </div>
      )}

      {activeReport && selectedRec ? (
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="space-y-4 rounded-lg border border-slate-200 bg-white p-5 shadow-xs lg:col-span-7">
            <div className="flex flex-wrap items-center gap-2 border-b border-slate-200 pb-3">
              <ReviewStatusBadge status={reviewStatus} />
            </div>

            <div>
              <label htmlFor="rep-title" className="block text-xs font-medium text-slate-700">
                Report Title
              </label>
              <input
                id="rep-title"
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="mt-1 w-full rounded border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label htmlFor="rep-summary" className="block text-xs font-medium text-slate-700">
                Executive Summary (Editable)
              </label>
              <textarea
                id="rep-summary"
                rows={5}
                value={execSummary}
                onChange={(e) => setExecSummary(e.target.value)}
                className="mt-1 w-full rounded border border-slate-300 px-3 py-2 text-sm leading-relaxed"
              />
            </div>

            <div>
              <label htmlFor="rep-notes" className="block text-xs font-medium text-slate-700">
                Additional Notes & Commentary
              </label>
              <textarea
                id="rep-notes"
                rows={4}
                value={additionalNotes}
                onChange={(e) => setAdditionalNotes(e.target.value)}
                placeholder="Add human observations, redaction notes, or report addenda..."
                className="mt-1 w-full rounded border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="rep-status" className="block text-xs font-medium text-slate-700">
                  Human Review Status
                </label>
                <select
                  id="rep-status"
                  value={reviewStatus}
                  onChange={(e) => setReviewStatus(e.target.value as ReviewStatus)}
                  className="mt-1 w-full rounded border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  <option value="draft_ai">AI-Generated Draft (Unreviewed)</option>
                  <option value="in_review">In Human Review</option>
                  <option value="reviewed_approved">Human Reviewed & Approved</option>
                </select>
              </div>
              <div>
                <label htmlFor="rep-reviewer" className="block text-xs font-medium text-slate-700">
                  Reviewer Sign-Off Notes
                </label>
                <input
                  id="rep-reviewer"
                  type="text"
                  value={reviewerNotes}
                  onChange={(e) => setReviewerNotes(e.target.value)}
                  placeholder="Initials / verification remarks"
                  className="mt-1 w-full rounded border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>

            <div className="flex flex-wrap justify-end gap-3 pt-2">
              <button
                type="button"
                disabled={saving}
                onClick={() => handleSave(false)}
                className="inline-flex items-center gap-1.5 rounded border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-800 hover:bg-slate-50 disabled:opacity-60"
              >
                <Save className="h-4 w-4" aria-hidden="true" />
                Save Changes (v{activeReport.version})
              </button>
              <button
                type="button"
                disabled={saving}
                onClick={() => handleSave(true)}
                className="inline-flex items-center gap-1.5 rounded bg-[#1D4ED8] px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60"
              >
                <FilePlus2 className="h-4 w-4" aria-hidden="true" />
                Save as New Version (v{reports.length + 1})
              </button>
            </div>
          </div>

          <div className="space-y-4 rounded-lg border border-slate-200 bg-white p-5 shadow-xs lg:col-span-5">
            <h2 className="border-b border-slate-200 pb-2 text-sm font-bold text-[#0F1E36]">
              Included Structured Sections in PDF
            </h2>
            <ul className="space-y-2 text-xs text-slate-700">
              <li>
                • <strong>Executive Summary:</strong> {execSummary.slice(0, 120)}
                {execSummary.length > 120 ? "..." : ""}
              </li>
              <li>
                • <strong>Source Claims:</strong>{" "}
                {(activeReport.content_json?.source_claims || []).length} timestamped item(s)
              </li>
              <li>
                • <strong>AI Interpretations:</strong>{" "}
                {(activeReport.content_json?.ai_interpretations || []).length} draft note(s)
              </li>
              <li>
                • <strong>Topics:</strong> {(activeReport.content_json?.topics || []).length} window(s)
              </li>
              <li>
                • <strong>Chronological Overview:</strong>{" "}
                {(activeReport.content_json?.chronological_overview || []).length} entry(ies)
              </li>
              <li>
                • <strong>Important Passages:</strong>{" "}
                {(activeReport.content_json?.important_passages || []).length} passage(s)
              </li>
              <li>
                • <strong>Decisions:</strong>{" "}
                {(activeReport.content_json?.decisions || []).length} recorded decision(s)
              </li>
              <li>
                • <strong>Action Items:</strong>{" "}
                {(activeReport.content_json?.action_items || []).length} tracked item(s)
              </li>
              <li>
                • <strong>Potential Inconsistencies:</strong>{" "}
                {(activeReport.content_json?.inconsistencies || []).length} comparison(s)
              </li>
              <li>
                • <strong>Transcript Appendix:</strong>{" "}
                {(activeReport.content_json?.transcript_appendix || []).length} timestamped segment(s)
              </li>
            </ul>
          </div>
        </div>
      ) : (
        <div className="rounded-lg border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          No completed recordings with generated reports are available yet.
        </div>
      )}
    </div>
  );
};
