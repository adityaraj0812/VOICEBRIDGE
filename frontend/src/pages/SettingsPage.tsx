import React, { useEffect, useState } from "react";
import { CheckCircle2, Database, KeyRound, Lock, ShieldAlert } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { AuditLogItem, RecordingSummary } from "../types";
import { formatDateTime } from "../utils/format";

export const SettingsPage: React.FC = () => {
  const { systemStatus, refreshStatus, user } = useAuth();
  const [recordings, setRecordings] = useState<RecordingSummary[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogItem[]>([]);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  const loadAll = async () => {
    await refreshStatus();
    const [recs, logs] = await Promise.all([api.listRecordings(), api.listAuditLogs()]);
    setRecordings(recs);
    setAuditLogs(logs);
  };

  useEffect(() => {
    document.title = "Governance & Settings | VOICEBRIDGE";
    loadAll();
  }, []);

  const handleRetentionChange = async (recId: string, days: number, isPrivate: boolean) => {
    setSavedMsg(null);
    await api.updateRetention(recId, days, isPrivate);
    setSavedMsg("Retention & privacy policy updated.");
    await loadAll();
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div>
        <h1 id="main-heading" tabIndex={-1} className="text-2xl font-bold text-[#0F1E36]">
          Governance, Security & Settings
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Backend AI configuration status, storage/encryption architecture, recording retention controls, and immutable access logs.
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center gap-2">
            <KeyRound className="h-5 w-5 text-[#0F1E36]" aria-hidden="true" />
            <h2 className="text-base font-semibold text-[#0F1E36]">
              Google Gemini API Integration (Server-Side Only)
            </h2>
          </div>
          {systemStatus?.gemini_configured ? (
            <div className="mt-3 flex items-start gap-2 rounded border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <div>
                <p className="font-semibold">Connected ({systemStatus.gemini_model})</p>
                <p className="mt-0.5">
                  API credentials are loaded exclusively via backend environment variables and never exposed to client code.
                </p>
              </div>
            </div>
          ) : (
            <div className="mt-3 flex items-start gap-2 rounded border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950">
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
              <div>
                <p className="font-semibold">Configuration Required for Live Audio Processing</p>
                <p className="mt-1">
                  Set <code className="rounded bg-amber-100 px-1 font-mono">GEMINI_API_KEY=your_key</code> in{" "}
                  <code className="rounded bg-amber-100 px-1 font-mono">backend/.env</code> and restart the FastAPI backend to enable live audio transcription and analysis.
                </p>
              </div>
            </div>
          )}
        </div>

        <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center gap-2">
            <Database className="h-5 w-5 text-[#0F1E36]" aria-hidden="true" />
            <h2 className="text-base font-semibold text-[#0F1E36]">
              Data, Storage & Security Architecture
            </h2>
          </div>
          <dl className="mt-3 grid grid-cols-2 gap-2 text-xs">
            <dt className="text-slate-500">Database Engine:</dt>
            <dd className="font-semibold text-slate-900 uppercase">
              {systemStatus?.database_backend || "sqlite"} (PostgreSQL-ready)
            </dd>
            <dt className="text-slate-500">Storage Backend:</dt>
            <dd className="font-semibold text-slate-900 uppercase">
              {systemStatus?.storage_backend || "local"} (S3/GCS interface)
            </dd>
            <dt className="text-slate-500">Encryption at Rest:</dt>
            <dd className="font-semibold text-slate-900">
              {systemStatus?.encryption_at_rest_enabled ? "Fernet AES Enabled" : "Optional (Set ENCRYPTION_KEY)"}
            </dd>
            <dt className="text-slate-500">Chunking Policy:</dt>
            <dd className="font-semibold text-slate-900 tabular-nums">
              {systemStatus?.audio_chunk_seconds}s window / {systemStatus?.audio_overlap_seconds}s overlap
            </dd>
            <dt className="text-slate-500">Signed-in Role:</dt>
            <dd className="font-semibold text-slate-900 uppercase">{user?.role}</dd>
            <dt className="text-slate-500">Gmail OTP SMTP:</dt>
            <dd className="font-semibold text-slate-900">
              {systemStatus?.smtp_configured ? "Configured (smtp.gmail.com)" : "Dev Preview (Set SMTP_USER/SMTP_PASSWORD)"}
            </dd>
          </dl>
        </div>
      </div>

      {savedMsg && (
        <div role="status" className="rounded border border-emerald-200 bg-emerald-50 p-3 text-xs font-medium text-emerald-800">
          {savedMsg}
        </div>
      )}

      <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex items-center gap-2">
          <Lock className="h-4 w-4 text-[#0F1E36]" aria-hidden="true" />
          <h2 className="text-base font-semibold text-[#0F1E36]">
            Recording Privacy & Retention Controls
          </h2>
        </div>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full border-collapse text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
              <tr>
                <th scope="col" className="px-3 py-2">Recording</th>
                <th scope="col" className="px-3 py-2">Visibility</th>
                <th scope="col" className="px-3 py-2">Retention Window</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {recordings.map((rec) => (
                <tr key={rec.id}>
                  <td className="px-3 py-2 font-medium text-slate-900">{rec.title}</td>
                  <td className="px-3 py-2">
                    <select
                      aria-label={`Visibility for ${rec.title}`}
                      value={rec.is_private ? "private" : "shared"}
                      onChange={(e) =>
                        handleRetentionChange(rec.id, rec.retention_days, e.target.value === "private")
                      }
                      className="rounded border border-slate-300 bg-white px-2 py-1 text-xs"
                    >
                      <option value="private">Private (Owner / Reviewer / Admin)</option>
                      <option value="shared">Workspace Shared</option>
                    </select>
                  </td>
                  <td className="px-3 py-2">
                    <select
                      aria-label={`Retention days for ${rec.title}`}
                      value={rec.retention_days}
                      onChange={(e) =>
                        handleRetentionChange(rec.id, Number(e.target.value), rec.is_private)
                      }
                      className="rounded border border-slate-300 bg-white px-2 py-1 text-xs"
                    >
                      <option value={30}>30 days</option>
                      <option value={90}>90 days</option>
                      <option value={180}>180 days</option>
                      <option value={365}>365 days</option>
                    </select>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-xs">
        <h2 className="text-base font-semibold text-[#0F1E36]">
          Access & Modification Audit Log
        </h2>
        <div className="mt-3 max-h-72 overflow-auto">
          <table className="w-full border-collapse text-left text-xs">
            <thead className="sticky top-0 border-b border-slate-200 bg-slate-50 text-slate-600">
              <tr>
                <th scope="col" className="px-3 py-2">Timestamp</th>
                <th scope="col" className="px-3 py-2">User</th>
                <th scope="col" className="px-3 py-2">Action</th>
                <th scope="col" className="px-3 py-2">Resource</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {auditLogs.map((log) => (
                <tr key={log.id}>
                  <td className="px-3 py-2 text-slate-500 tabular-nums">
                    {formatDateTime(log.created_at)}
                  </td>
                  <td className="px-3 py-2 font-medium text-slate-800">{log.user_email}</td>
                  <td className="px-3 py-2 font-mono text-[11px] text-blue-800">{log.action}</td>
                  <td className="px-3 py-2 text-slate-600">
                    {log.resource_type} {log.resource_id ? `(${log.resource_id.slice(0, 8)}...)` : ""}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
