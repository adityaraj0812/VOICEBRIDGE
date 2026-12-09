import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  FileText,
  RefreshCw,
} from "lucide-react";
import { api } from "../api/client";
import { AudioPlayer } from "../components/AudioPlayer";
import { FindingsPanel } from "../components/FindingsPanel";
import type { AppRoute } from "../components/Layout";
import { ProcessingStatusBadge } from "../components/StatusBadge";
import { TranscriptViewer } from "../components/TranscriptViewer";
import type { AnalysisResult, RecordingDetail, ReviewStatus } from "../types";
import { formatBytes, formatTimestamp } from "../utils/format";

interface AnalysisWorkspacePageProps {
  recordingId: string;
  initialSeek?: number;
  onNavigate: (r: AppRoute) => void;
}

export const AnalysisWorkspacePage: React.FC<AnalysisWorkspacePageProps> = ({
  recordingId,
  initialSeek,
  onNavigate,
}) => {
  const [recording, setRecording] = useState<RecordingDetail | null>(null);
  const [analysis, setAnalysis] = useState<AnalysisResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [currentTime, setCurrentTime] = useState(0);
  const [seekCommand, setSeekCommand] = useState<{ seconds: number; nonce: number } | null>(
    initialSeek != null ? { seconds: initialSeek, nonce: 1 } : null
  );
  const [reanalyzing, setReanalyzing] = useState(false);
  const [retrying, setRetrying] = useState(false);

  const loadWorkspace = async (silent = false) => {
    if (!silent) setLoading(true);
    try {
      const rec = await api.getRecording(recordingId);
      setRecording(rec);
      document.title = `${rec.title} | VOICEBRIDGE`;
      if (rec.status === "completed") {
        try {
          const an = await api.getAnalysis(recordingId);
          setAnalysis(an);
        } catch {
          setAnalysis(null);
        }
      }
      setError(null);
    } catch (err: any) {
      setError(err.message || "Failed to load recording workspace.");
    } finally {
      if (!silent) setLoading(false);
    }
  };

  useEffect(() => {
    loadWorkspace();
  }, [recordingId]);

  useEffect(() => {
    if (initialSeek != null) {
      setSeekCommand({ seconds: initialSeek, nonce: Date.now() });
    }
  }, [initialSeek]);

  useEffect(() => {
    if (!recording) return;
    const inProgress = ["queued", "chunking", "transcribing", "analyzing"].includes(
      recording.status
    );
    if (!inProgress) return;
    const timer = window.setInterval(() => {
      loadWorkspace(true);
    }, 2500);
    return () => window.clearInterval(timer);
  }, [recording?.status, recordingId]);

  const handleSeek = (seconds: number) => {
    setSeekCommand({ seconds, nonce: Date.now() });
  };

  const handleUpdateSpeaker = async (speakerId: string, customLabel: string, note: string) => {
    await api.updateSpeaker(recordingId, speakerId, customLabel, note);
    await loadWorkspace(true);
  };

  const handleUpdateSegment = async (segmentId: string, text: string) => {
    await api.updateSegment(recordingId, segmentId, text);
    await loadWorkspace(true);
  };

  const handleReviewStatusChange = async (status: ReviewStatus) => {
    const updated = await api.updateAnalysisReview(recordingId, status);
    setAnalysis(updated);
  };

  const handleActionStatusChange = async (
    itemId: string,
    status: "open" | "in_progress" | "done"
  ) => {
    await api.updateActionItem(itemId, { status });
    await loadWorkspace(true);
  };

  const handleRetry = async () => {
    setRetrying(true);
    try {
      const updated = await api.retryRecording(recordingId);
      setRecording((prev) => (prev ? { ...prev, ...updated } : prev));
    } catch (err: any) {
      setError(err.message || "Retry failed.");
    } finally {
      setRetrying(false);
    }
  };

  const handleReanalyze = async () => {
    setReanalyzing(true);
    setError(null);
    try {
      await api.reanalyzeRecording(recordingId);
      await loadWorkspace(true);
    } catch (err: any) {
      setError(err.message || "Re-analysis failed.");
    } finally {
      setReanalyzing(false);
    }
  };

  if (loading) {
    return (
      <div className="mx-auto max-w-7xl p-10 text-center text-sm text-slate-600">
        Loading analysis workspace...
      </div>
    );
  }

  if (!recording) {
    return (
      <div className="mx-auto max-w-3xl rounded-lg border border-red-200 bg-red-50 p-6 text-sm text-red-800">
        {error || "Recording not found."}
      </div>
    );
  }

  const isProcessing = ["queued", "chunking", "transcribing", "analyzing"].includes(
    recording.status
  );

  return (
    <div className="mx-auto max-w-7xl space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <button
            type="button"
            onClick={() => onNavigate({ name: "dashboard" })}
            className="mb-2 inline-flex items-center gap-1 text-xs font-medium text-[#1D4ED8] hover:underline"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            Back to Dashboard
          </button>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 id="main-heading" tabIndex={-1} className="text-xl font-bold text-[#0F1E36] sm:text-2xl">
              {recording.title}
            </h1>
          </div>
          <div className="mt-1.5 flex flex-wrap items-center gap-2.5 text-xs text-slate-600">
            <ProcessingStatusBadge status={recording.status} />
            <span>Ref: {recording.reference_code || "None"}</span>
            <span>•</span>
            <span className="tabular-nums">Duration: {formatTimestamp(recording.duration_seconds)}</span>
            <span>•</span>
            <span>{formatBytes(recording.file_size_bytes)}</span>
            {recording.sample_rate && <span>• {recording.sample_rate} Hz</span>}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {recording.status === "completed" && (
            <button
              type="button"
              onClick={() => onNavigate({ name: "reports", recordingId: recording.id })}
              className="inline-flex items-center gap-1.5 rounded bg-[#0F1E36] px-4 py-2 text-sm font-semibold text-white hover:bg-[#172e52]"
            >
              <FileText className="h-4 w-4" aria-hidden="true" />
              Report Editor & PDF
            </button>
          )}
        </div>
      </div>

      {isProcessing && (
        <div
          role="status"
          className="rounded-lg border border-blue-200 bg-blue-50 p-4 text-sm text-blue-950"
        >
          <p className="font-semibold">{recording.status_detail}</p>
          <p className="mt-1 text-xs text-blue-800">
            Long recordings are automatically segmented with overlap preservation and global timestamp mapping. This view refreshes automatically.
          </p>
        </div>
      )}

      {recording.status === "failed" && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-900"
        >
          <div className="flex items-start gap-2.5">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-red-700" aria-hidden="true" />
            <div>
              <p className="font-semibold">{recording.status_detail}</p>
              <p className="mt-1 text-xs">{recording.error_message}</p>
            </div>
          </div>
          <button
            type="button"
            disabled={retrying}
            onClick={handleRetry}
            className="inline-flex items-center gap-1.5 rounded bg-red-700 px-3.5 py-2 text-xs font-semibold text-white hover:bg-red-800 disabled:opacity-60"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            {retrying ? "Retrying..." : "Retry Processing"}
          </button>
        </div>
      )}

      {error && (
        <div role="alert" className="rounded border border-red-200 bg-red-50 p-3 text-xs font-medium text-red-800">
          {error}
        </div>
      )}

      <AudioPlayer
        recordingId={recording.id}
        durationHint={recording.duration_seconds}
        segments={recording.segments}
        seekCommand={seekCommand}
        onTimeUpdate={setCurrentTime}
      />

      <div className="grid gap-5 lg:grid-cols-12">
        <div className="lg:col-span-5">
          <TranscriptViewer
            speakers={recording.speakers}
            segments={recording.segments}
            currentTime={currentTime}
            onSeekAudio={handleSeek}
            onUpdateSpeaker={handleUpdateSpeaker}
            onUpdateSegment={handleUpdateSegment}
          />
        </div>
        <div className="lg:col-span-7">
          <FindingsPanel
            recordingId={recording.id}
            analysis={analysis}
            onSeekAudio={handleSeek}
            onReviewStatusChange={handleReviewStatusChange}
            onActionStatusChange={handleActionStatusChange}
            onReanalyze={handleReanalyze}
            reanalyzing={reanalyzing}
          />
        </div>
      </div>
    </div>
  );
};
