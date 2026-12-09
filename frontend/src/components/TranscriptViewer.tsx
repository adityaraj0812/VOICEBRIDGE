import React, { useState } from "react";
import { Check, Edit3, Play, Search, UserCog, X } from "lucide-react";
import type { Speaker, TranscriptSegment } from "../types";
import { formatTimestamp } from "../utils/format";

interface TranscriptViewerProps {
  speakers: Speaker[];
  segments: TranscriptSegment[];
  currentTime: number;
  onSeekAudio: (seconds: number) => void;
  onUpdateSpeaker: (speakerId: string, customLabel: string, note: string) => Promise<void>;
  onUpdateSegment: (segmentId: string, text: string) => Promise<void>;
}

export const TranscriptViewer: React.FC<TranscriptViewerProps> = ({
  speakers,
  segments,
  currentTime,
  onSeekAudio,
  onUpdateSpeaker,
  onUpdateSegment,
}) => {
  const [filterQuery, setFilterQuery] = useState("");
  const [editingSpeakerId, setEditingSpeakerId] = useState<string | null>(null);
  const [speakerInput, setSpeakerInput] = useState("");
  const [speakerNoteInput, setSpeakerNoteInput] = useState("");
  const [editingSegId, setEditingSegId] = useState<string | null>(null);
  const [segDraftText, setSegDraftText] = useState("");
  const [saving, setSaving] = useState(false);

  const filtered = segments.filter((seg) => {
    if (!filterQuery.trim()) return true;
    const q = filterQuery.toLowerCase();
    return (
      seg.text.toLowerCase().includes(q) ||
      seg.speaker_label.toLowerCase().includes(q)
    );
  });

  const startEditSpeaker = (spk: Speaker) => {
    setEditingSpeakerId(spk.id);
    setSpeakerInput(spk.custom_label || spk.default_label);
    setSpeakerNoteInput(spk.role_or_note || "");
  };

  const saveSpeaker = async () => {
    if (!editingSpeakerId) return;
    setSaving(true);
    try {
      await onUpdateSpeaker(editingSpeakerId, speakerInput, speakerNoteInput);
      setEditingSpeakerId(null);
    } finally {
      setSaving(false);
    }
  };

  const saveSegment = async (segId: string) => {
    if (!segDraftText.trim()) return;
    setSaving(true);
    try {
      await onUpdateSegment(segId, segDraftText);
      setEditingSegId(null);
    } finally {
      setSaving(false);
    }
  };

  return (
    <section
      aria-label="Timestamped Transcript Viewer"
      className="flex h-full flex-col rounded-lg border border-slate-200 bg-white shadow-xs"
    >
      <div className="border-b border-slate-200 p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-base font-semibold text-[#0F1E36]">
            Timestamped Transcript ({segments.length} segments)
          </h2>
          <div className="relative w-full sm:w-64">
            <label htmlFor="transcript-filter" className="visually-hidden">
              Filter transcript passages
            </label>
            <Search
              className="pointer-events-none absolute top-2.5 left-2.5 h-4 w-4 text-slate-400"
              aria-hidden="true"
            />
            <input
              id="transcript-filter"
              type="search"
              value={filterQuery}
              onChange={(e) => setFilterQuery(e.target.value)}
              placeholder="Filter transcript text or speaker..."
              className="w-full rounded border border-slate-300 py-1.5 pr-3 pl-8 text-sm text-slate-900 placeholder:text-slate-400"
            />
          </div>
        </div>

        {speakers.length > 0 && (
          <div className="mt-3">
            <p className="mb-1.5 text-xs font-medium text-slate-500">
              Speaker Labels (Click to rename):
            </p>
            <div className="flex flex-wrap gap-2">
              {speakers.map((spk) => (
                <button
                  key={spk.id}
                  type="button"
                  onClick={() => startEditSpeaker(spk)}
                  className="inline-flex items-center gap-1.5 rounded border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-800 hover:border-blue-300 hover:bg-blue-50"
                >
                  <UserCog className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
                  <span>{spk.display_label}</span>
                  {spk.custom_label && (
                    <span className="text-slate-400">({spk.default_label})</span>
                  )}
                </button>
              ))}
            </div>
          </div>
        )}

        {editingSpeakerId && (
          <div className="mt-3 rounded-md border border-blue-200 bg-blue-50/70 p-3">
            <div className="grid gap-2 sm:grid-cols-2">
              <div>
                <label
                  htmlFor="speaker-label-input"
                  className="block text-xs font-medium text-slate-700"
                >
                  Custom Speaker Label
                </label>
                <input
                  id="speaker-label-input"
                  type="text"
                  value={speakerInput}
                  onChange={(e) => setSpeakerInput(e.target.value)}
                  className="mt-1 w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                />
              </div>
              <div>
                <label
                  htmlFor="speaker-note-input"
                  className="block text-xs font-medium text-slate-700"
                >
                  Role / Note (Optional)
                </label>
                <input
                  id="speaker-note-input"
                  type="text"
                  value={speakerNoteInput}
                  onChange={(e) => setSpeakerNoteInput(e.target.value)}
                  placeholder="e.g., Operations Chair"
                  className="mt-1 w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                />
              </div>
            </div>
            <div className="mt-2.5 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setEditingSpeakerId(null)}
                className="rounded border border-slate-300 bg-white px-3 py-1 text-xs font-medium text-slate-700"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={saving}
                onClick={saveSpeaker}
                className="rounded bg-[#1D4ED8] px-3 py-1 text-xs font-medium text-white hover:bg-blue-800 disabled:opacity-60"
              >
                Save Speaker Label
              </button>
            </div>
          </div>
        )}
      </div>

      <div className="max-h-[620px] flex-1 divide-y divide-slate-100 overflow-y-auto p-2">
        {filtered.length === 0 ? (
          <p className="p-6 text-center text-sm text-slate-500">
            No transcript segments match your filter.
          </p>
        ) : (
          filtered.map((seg) => {
            const isActive =
              currentTime >= seg.start_seconds && currentTime <= seg.end_seconds + 0.3;
            const isEditing = editingSegId === seg.id;
            return (
              <div
                key={seg.id}
                className={`rounded-md p-3 transition ${
                  isActive ? "bg-blue-50/90 ring-1 ring-blue-300" : "hover:bg-slate-50"
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => onSeekAudio(seg.start_seconds)}
                      aria-label={`Play audio from ${formatTimestamp(seg.start_seconds)}`}
                      className="inline-flex items-center gap-1 rounded border border-blue-200 bg-blue-50 px-2 py-0.5 text-xs font-semibold text-blue-800 tabular-nums hover:bg-blue-100"
                    >
                      <Play className="h-3 w-3" aria-hidden="true" />
                      {formatTimestamp(seg.start_seconds)}
                    </button>
                    <span className="text-xs font-semibold text-[#0F1E36]">
                      {seg.speaker_label}
                    </span>
                    {seg.is_edited && (
                      <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[11px] font-medium text-slate-600">
                        Edited
                      </span>
                    )}
                  </div>

                  {!isEditing && (
                    <button
                      type="button"
                      onClick={() => {
                        setEditingSegId(seg.id);
                        setSegDraftText(seg.text);
                      }}
                      className="inline-flex items-center gap-1 rounded px-2 py-1 text-xs text-slate-500 hover:bg-slate-200/60 hover:text-slate-800"
                    >
                      <Edit3 className="h-3 w-3" aria-hidden="true" />
                      Correct
                    </button>
                  )}
                </div>

                {isEditing ? (
                  <div className="mt-2">
                    <label htmlFor={`edit-seg-${seg.id}`} className="visually-hidden">
                      Edit transcript segment text
                    </label>
                    <textarea
                      id={`edit-seg-${seg.id}`}
                      rows={3}
                      value={segDraftText}
                      onChange={(e) => setSegDraftText(e.target.value)}
                      className="w-full rounded border border-blue-300 p-2 text-sm text-slate-900"
                    />
                    <div className="mt-2 flex justify-end gap-2">
                      <button
                        type="button"
                        onClick={() => setEditingSegId(null)}
                        className="inline-flex items-center gap-1 rounded border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700"
                      >
                        <X className="h-3 w-3" aria-hidden="true" />
                        Cancel
                      </button>
                      <button
                        type="button"
                        disabled={saving}
                        onClick={() => saveSegment(seg.id)}
                        className="inline-flex items-center gap-1 rounded bg-[#1D4ED8] px-2.5 py-1 text-xs font-medium text-white hover:bg-blue-800"
                      >
                        <Check className="h-3 w-3" aria-hidden="true" />
                        Save Correction
                      </button>
                    </div>
                  </div>
                ) : (
                  <p className="mt-1.5 text-sm leading-relaxed text-slate-800">{seg.text}</p>
                )}
              </div>
            );
          })
        )}
      </div>
    </section>
  );
};
