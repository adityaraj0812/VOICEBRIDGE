import React, { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, FileAudio, Lock, UploadCloud } from "lucide-react";
import { api } from "../api/client";
import type { AppRoute } from "../components/Layout";
import { useAuth } from "../context/AuthContext";
import { formatBytes } from "../utils/format";

interface UploadPageProps {
  onNavigate: (r: AppRoute) => void;
}

const ACCEPTED_EXTS = [".mp3", ".wav", ".m4a"];

export const UploadPage: React.FC<UploadPageProps> = ({ onNavigate }) => {
  const { systemStatus } = useAuth();
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [referenceCode, setReferenceCode] = useState("");
  const [recordedDate, setRecordedDate] = useState(new Date().toISOString().slice(0, 10));
  const [contextNote, setContextNote] = useState("");
  const [isPrivate, setIsPrivate] = useState(true);
  const [uploadPct, setUploadPct] = useState<number>(0);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    document.title = "Upload Audio | VOICEBRIDGE";
  }, []);

  const handleFileSelect = (selected: File | null) => {
    setError(null);
    if (!selected) return;
    const lower = selected.name.toLowerCase();
    const validExt = ACCEPTED_EXTS.some((ext) => lower.endsWith(ext));
    if (!validExt) {
      setError("Unsupported file format. Please select an MP3, WAV, or M4A audio file.");
      setFile(null);
      return;
    }
    const maxBytes = (systemStatus?.max_upload_size_mb || 200) * 1024 * 1024;
    if (selected.size > maxBytes) {
      setError(`File exceeds ${systemStatus?.max_upload_size_mb || 200} MB maximum size.`);
      setFile(null);
      return;
    }
    setFile(selected);
    if (!title.trim()) {
      setTitle(selected.name.replace(/\.[^.]+$/, "").replace(/[_-]+/g, " "));
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) {
      setError("Please select an audio file to upload.");
      return;
    }
    setError(null);
    setUploading(true);
    setUploadPct(0);

    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("title", title.trim() || file.name);
      fd.append("reference_code", referenceCode.trim());
      fd.append("recorded_date", recordedDate);
      fd.append("authorization_note", contextNote.trim());
      fd.append("is_private", String(isPrivate));

      const created = await api.uploadRecordingWithProgress(fd, setUploadPct);
      onNavigate({ name: "analysis", recordingId: created.id });
    } catch (err: any) {
      setError(err.message || "Audio upload failed.");
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 id="main-heading" tabIndex={-1} className="text-2xl font-bold text-[#0F1E36]">
          Upload Audio Recording
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Supported formats: MP3, WAV, and M4A (up to {systemStatus?.max_upload_size_mb || 200} MB). Long recordings are processed in overlapping chunks with global timestamp alignment.
        </p>
      </div>

      <div className="flex items-start gap-2.5 rounded-lg border border-slate-200 bg-white px-4 py-3 text-xs text-slate-600 shadow-xs">
        <Lock className="mt-0.5 h-4 w-4 shrink-0 text-[#0F1E36]" aria-hidden="true" />
        <span>
          Privacy-first upload: VOICEBRIDGE does not ask why you are recording or categorize your use case. Recordings default to private access.
        </span>
      </div>

      {systemStatus && !systemStatus.gemini_configured && (
        <div
          role="status"
          className="flex items-start gap-3 rounded-lg border border-amber-300 bg-amber-50 p-4 text-sm text-amber-950"
        >
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" aria-hidden="true" />
          <div>
            <p className="font-semibold">Gemini API Key Not Configured on Backend</p>
            <p className="mt-1 text-xs leading-relaxed">
              You can still upload and inspect audio metadata, but real Gemini transcription and structured analysis require setting{" "}
              <code className="rounded bg-amber-100 px-1 py-0.5 font-mono">GEMINI_API_KEY</code> in{" "}
              <code className="rounded bg-amber-100 px-1 py-0.5 font-mono">backend/.env</code>. Once configured, click <strong>Retry Processing</strong> on any uploaded recording.
            </p>
          </div>
        </div>
      )}

      <form
        onSubmit={handleSubmit}
        className="space-y-5 rounded-lg border border-slate-200 bg-white p-6 shadow-xs"
      >
        <div>
          <label htmlFor="audio-file-input" className="block text-xs font-medium text-slate-700">
            Audio File (MP3, WAV, M4A) <span aria-hidden="true">*</span>
          </label>
          <div
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              handleFileSelect(e.dataTransfer.files?.[0] || null);
            }}
            className="mt-1.5 flex flex-col items-center justify-center rounded-lg border-2 border-dashed border-slate-300 bg-slate-50 p-6 text-center hover:border-blue-400"
          >
            <UploadCloud className="h-8 w-8 text-slate-400" aria-hidden="true" />
            <p className="mt-2 text-sm font-medium text-slate-700">
              Drag and drop your recording here, or browse your computer
            </p>
            <input
              id="audio-file-input"
              name="file"
              type="file"
              accept=".mp3,.wav,.m4a,audio/mpeg,audio/wav,audio/mp4,audio/x-m4a"
              onChange={(e) => handleFileSelect(e.target.files?.[0] || null)}
              className="mt-3 text-xs text-slate-600 file:mr-3 file:rounded file:border-0 file:bg-[#0F1E36] file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-white hover:file:bg-[#172e52]"
            />
          </div>

          {file && (
            <div className="mt-3 flex items-center justify-between rounded border border-emerald-200 bg-emerald-50/60 px-3 py-2 text-xs">
              <div className="flex items-center gap-2">
                <FileAudio className="h-4 w-4 text-emerald-700" aria-hidden="true" />
                <span className="font-semibold text-slate-900">{file.name}</span>
                <span className="text-slate-600">({formatBytes(file.size)})</span>
              </div>
              <CheckCircle2 className="h-4 w-4 text-emerald-700" aria-hidden="true" />
            </div>
          )}
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="rec-title" className="block text-xs font-medium text-slate-700">
              Recording Title <span aria-hidden="true">*</span>
            </label>
            <input
              id="rec-title"
              name="title"
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Session Recording — Dec 05"
              className="mt-1 w-full rounded border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label htmlFor="rec-ref" className="block text-xs font-medium text-slate-700">
              Reference Code (Optional)
            </label>
            <input
              id="rec-ref"
              name="reference_code"
              type="text"
              value={referenceCode}
              onChange={(e) => setReferenceCode(e.target.value)}
              placeholder="e.g., REF-2026-041"
              className="mt-1 w-full rounded border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="rec-date" className="block text-xs font-medium text-slate-700">
              Recording Date
            </label>
            <input
              id="rec-date"
              name="recorded_date"
              type="date"
              value={recordedDate}
              onChange={(e) => setRecordedDate(e.target.value)}
              className="mt-1 w-full rounded border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div className="flex items-center gap-2 pt-5">
            <input
              id="rec-private"
              name="is_private"
              type="checkbox"
              checked={isPrivate}
              onChange={(e) => setIsPrivate(e.target.checked)}
              className="h-4 w-4 accent-[#1D4ED8]"
            />
            <label htmlFor="rec-private" className="text-xs font-medium text-slate-700">
              Keep recording private to my account (and authorised reviewers/admins)
            </label>
          </div>
        </div>

        <div>
          <label htmlFor="rec-auth-note" className="block text-xs font-medium text-slate-700">
            Personal Notes (Optional)
          </label>
          <textarea
            id="rec-auth-note"
            name="authorization_note"
            rows={2}
            value={contextNote}
            onChange={(e) => setContextNote(e.target.value)}
            placeholder="Optional notes for your own reference..."
            className="mt-1 w-full rounded border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        {uploading && (
          <div className="space-y-1.5">
            <div className="flex justify-between text-xs font-medium text-slate-700">
              <span>Uploading audio to secure backend...</span>
              <span className="tabular-nums">{uploadPct}%</span>
            </div>
            <progress value={uploadPct} max={100} className="h-2 w-full accent-[#1D4ED8]" />
          </div>
        )}

        {error && (
          <p role="alert" className="rounded border border-red-200 bg-red-50 px-3 py-2 text-xs font-medium text-red-800">
            {error}
          </p>
        )}

        <div className="flex justify-end gap-3 pt-2">
          <button
            type="button"
            onClick={() => onNavigate({ name: "dashboard" })}
            className="rounded border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={uploading || !file}
            className="rounded bg-[#0F1E36] px-5 py-2 text-sm font-semibold text-white hover:bg-[#172e52] disabled:opacity-50"
          >
            {uploading ? "Uploading..." : "Upload & Start Processing"}
          </button>
        </div>
      </form>
    </div>
  );
};
