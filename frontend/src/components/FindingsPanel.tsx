import React, { useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardList,
  Clock,
  FileSearch,
  HelpCircle,
  Info,
  Play,
  Scale,
  Search,
  Sparkles,
} from "lucide-react";
import { api } from "../api/client";
import type { AnalysisResult, ReviewStatus, SearchResponse } from "../types";
import { formatTimestamp } from "../utils/format";
import { ReviewStatusBadge } from "./StatusBadge";

interface FindingsPanelProps {
  recordingId: string;
  analysis: AnalysisResult | null;
  onSeekAudio: (seconds: number) => void;
  onReviewStatusChange: (status: ReviewStatus) => Promise<void>;
  onActionStatusChange: (itemId: string, status: "open" | "in_progress" | "done") => Promise<void>;
  onReanalyze: () => Promise<void>;
  reanalyzing: boolean;
}

type TabKey = "summary" | "details" | "inconsistencies" | "search";

export const FindingsPanel: React.FC<FindingsPanelProps> = ({
  recordingId,
  analysis,
  onSeekAudio,
  onReviewStatusChange,
  onActionStatusChange,
  onReanalyze,
  reanalyzing,
}) => {
  const [activeTab, setActiveTab] = useState<TabKey>("summary");
  const [searchQuery, setSearchQuery] = useState("");
  const [searching, setSearching] = useState(false);
  const [searchResult, setSearchResult] = useState<SearchResponse | null>(null);
  const [searchError, setSearchError] = useState<string | null>(null);

  const runSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!searchQuery.trim()) return;
    setSearching(true);
    setSearchError(null);
    try {
      const res = await api.search({
        query: searchQuery.trim(),
        recording_id: recordingId,
        use_ai: true,
      });
      setSearchResult(res);
    } catch (err: any) {
      setSearchError(err.message || "Search failed.");
    } finally {
      setSearching(false);
    }
  };

  if (!analysis) {
    return (
      <section className="rounded-lg border border-slate-200 bg-white p-6 text-center shadow-xs">
        <p className="text-sm font-medium text-slate-700">
          Structured analysis is not yet available for this recording.
        </p>
      </section>
    );
  }

  const inconsistencies = analysis.findings.filter((f) => f.finding_type === "inconsistency");
  const importantPassages = analysis.findings.filter((f) => f.finding_type === "important_statement");

  return (
    <section
      aria-label="AI Findings and Verification Panel"
      className="flex h-full flex-col rounded-lg border border-slate-200 bg-white shadow-xs"
    >
      <div className="border-b border-slate-200 bg-slate-50 px-4 py-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <ReviewStatusBadge status={analysis.human_review_status} />
            <span className="text-xs text-slate-500">Model: {analysis.model_name}</span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <label htmlFor="analysis-review-select" className="visually-hidden">
              Update human review status
            </label>
            <select
              id="analysis-review-select"
              value={analysis.human_review_status}
              onChange={(e) => onReviewStatusChange(e.target.value as ReviewStatus)}
              className="rounded border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-800"
            >
              <option value="draft_ai">AI Draft (Unreviewed)</option>
              <option value="in_review">In Human Review</option>
              <option value="reviewed_approved">Human Reviewed & Approved</option>
            </select>
            <button
              type="button"
              disabled={reanalyzing}
              onClick={onReanalyze}
              className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-60"
            >
              <Sparkles className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
              {reanalyzing ? "Re-analyzing..." : "Re-analyze"}
            </button>
          </div>
        </div>

        <p className="mt-2 flex items-start gap-1.5 text-xs text-slate-600">
          <Scale className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#0F1E36]" aria-hidden="true" />
          <span>
            Objective verification protocol: VOICEBRIDGE surfaces timestamped passages, action items, and potential discrepancies strictly for human review.
          </span>
        </p>
      </div>

      <div
        role="tablist"
        aria-label="Findings sections"
        className="flex border-b border-slate-200 bg-white px-2 pt-1"
      >
        {[
          { id: "summary" as TabKey, label: "Summary & Claims" },
          { id: "details" as TabKey, label: "Timeline & Actions" },
          {
            id: "inconsistencies" as TabKey,
            label: `Inconsistencies (${inconsistencies.length})`,
          },
          { id: "search" as TabKey, label: "Search" },
        ].map((tab) => (
          <button
            key={tab.id}
            role="tab"
            type="button"
            aria-selected={activeTab === tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`border-b-2 px-3 py-2.5 text-xs font-semibold transition sm:text-sm ${
              activeTab === tab.id
                ? "border-[#1D4ED8] text-[#1D4ED8]"
                : "border-transparent text-slate-600 hover:text-slate-900"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      <div className="max-h-[600px] flex-1 space-y-5 overflow-y-auto p-4">
        {activeTab === "summary" && (
          <>
            <div>
              <h3 className="text-sm font-semibold text-[#0F1E36]">Executive Summary</h3>
              <p className="mt-1.5 text-sm leading-relaxed text-slate-700">
                {analysis.executive_summary}
              </p>
            </div>

            <div className="grid gap-4 md:grid-cols-2">
              <div className="rounded-md border border-slate-200 bg-slate-50/70 p-3.5">
                <h4 className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-[#0F1E36]">
                  <CheckCircle2 className="h-3.5 w-3.5 text-emerald-700" aria-hidden="true" />
                  Source Claims (Explicitly Stated)
                </h4>
                <ul className="mt-2.5 space-y-2.5">
                  {analysis.source_claims.length === 0 ? (
                    <li className="text-xs text-slate-500">No explicit source claims extracted.</li>
                  ) : (
                    analysis.source_claims.map((sc, i) => (
                      <li key={i} className="rounded border border-slate-200 bg-white p-2.5 text-xs">
                        <div className="mb-1 flex items-center justify-between gap-2">
                          <span className="font-semibold text-[#0F1E36]">{sc.speaker_label}</span>
                          <button
                            type="button"
                            onClick={() => onSeekAudio(sc.start_seconds)}
                            className="inline-flex items-center gap-1 rounded bg-blue-50 px-1.5 py-0.5 font-semibold text-blue-800 tabular-nums hover:bg-blue-100"
                          >
                            <Play className="h-2.5 w-2.5" aria-hidden="true" />
                            {formatTimestamp(sc.start_seconds)}
                          </button>
                        </div>
                        <p className="text-slate-700">{sc.claim}</p>
                      </li>
                    ))
                  )}
                </ul>
              </div>

              <div className="rounded-md border border-amber-200 bg-amber-50/40 p-3.5">
                <h4 className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-amber-900">
                  <Info className="h-3.5 w-3.5 text-amber-700" aria-hidden="true" />
                  AI Interpretations (Draft Analysis)
                </h4>
                <ul className="mt-2.5 space-y-2.5">
                  {analysis.ai_interpretations.length === 0 ? (
                    <li className="text-xs text-slate-500">No separate interpretations noted.</li>
                  ) : (
                    analysis.ai_interpretations.map((interp, i) => (
                      <li key={i} className="rounded border border-amber-200 bg-white p-2.5 text-xs">
                        <p className="text-slate-800">{interp.interpretation}</p>
                        {interp.uncertainty_note && (
                          <p className="mt-1.5 text-[11px] font-medium text-amber-900">
                            Uncertainty note: {interp.uncertainty_note}
                          </p>
                        )}
                      </li>
                    ))
                  )}
                </ul>
              </div>
            </div>

            <div>
              <h3 className="text-sm font-semibold text-[#0F1E36]">Topics & Time Windows</h3>
              <div className="mt-2 space-y-2">
                {analysis.topics.length === 0 ? (
                  <p className="text-xs text-slate-500">No topic segments extracted.</p>
                ) : (
                  analysis.topics.map((t, idx) => (
                    <div key={idx} className="rounded-md border border-slate-200 p-3">
                      <div className="flex items-center justify-between gap-2">
                        <p className="text-sm font-semibold text-slate-900">{t.topic}</p>
                        <button
                          type="button"
                          onClick={() => onSeekAudio(t.start_seconds)}
                          className="inline-flex items-center gap-1 rounded bg-blue-50 px-2 py-0.5 text-xs font-medium text-blue-800 tabular-nums hover:bg-blue-100"
                        >
                          <Play className="h-3 w-3" aria-hidden="true" />
                          {formatTimestamp(t.start_seconds)} – {formatTimestamp(t.end_seconds)}
                        </button>
                      </div>
                      <p className="mt-1 text-xs text-slate-600">{t.summary}</p>
                    </div>
                  ))
                )}
              </div>
            </div>

            {analysis.unresolved_questions.length > 0 && (
              <div>
                <h3 className="flex items-center gap-1.5 text-sm font-semibold text-[#0F1E36]">
                  <HelpCircle className="h-4 w-4 text-blue-700" aria-hidden="true" />
                  Unresolved Questions / Open Matters
                </h3>
                <ul className="mt-2 space-y-2">
                  {analysis.unresolved_questions.map((uq, i) => (
                    <li key={i} className="rounded border border-slate-200 bg-slate-50 p-2.5 text-xs">
                      <p className="font-semibold text-slate-900">{uq.question}</p>
                      {uq.context && <p className="mt-1 text-slate-600">{uq.context}</p>}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </>
        )}

        {activeTab === "details" && (
          <>
            {analysis.chronological_overview.length > 0 && (
              <div>
                <h3 className="flex items-center gap-1.5 text-sm font-semibold text-[#0F1E36]">
                  <Clock className="h-4 w-4 text-blue-700" aria-hidden="true" />
                  Chronological Overview
                </h3>
                <div className="mt-2 space-y-2">
                  {analysis.chronological_overview.map((c, idx) => (
                    <div
                      key={idx}
                      className="flex items-start justify-between gap-3 rounded border border-slate-200 p-3"
                    >
                      <div>
                        <p className="text-xs font-bold text-[#0F1E36]">{c.time_reference}</p>
                        <p className="mt-0.5 text-xs text-slate-700">{c.event_description}</p>
                      </div>
                      <button
                        type="button"
                        onClick={() => onSeekAudio(c.start_seconds)}
                        className="inline-flex shrink-0 items-center gap-1 rounded bg-blue-50 px-2 py-1 text-xs font-semibold text-blue-800 tabular-nums hover:bg-blue-100"
                      >
                        <Play className="h-3 w-3" aria-hidden="true" />
                        {formatTimestamp(c.start_seconds)}
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {importantPassages.length > 0 && (
              <div>
                <h3 className="text-sm font-semibold text-[#0F1E36]">
                  Important Speaker-Labelled Passages
                </h3>
                <div className="mt-2 space-y-2.5">
                  {importantPassages.map((imp) => (
                    <div key={imp.id} className="rounded-md border border-slate-200 p-3">
                      <p className="text-sm font-semibold text-slate-900">{imp.title}</p>
                      <p className="mt-1 text-xs text-slate-600">{imp.description}</p>
                      {imp.source_references.map((ref) => (
                        <div
                          key={ref.id}
                          className="mt-2 rounded border border-slate-200 bg-slate-50 p-2 text-xs"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-semibold text-[#0F1E36]">{ref.speaker_label}</span>
                            <button
                              type="button"
                              onClick={() => onSeekAudio(ref.start_seconds)}
                              className="inline-flex items-center gap-1 text-blue-700 hover:underline tabular-nums"
                            >
                              <Play className="h-3 w-3" aria-hidden="true" />
                              Play at {formatTimestamp(ref.start_seconds)}
                            </button>
                          </div>
                          <p className="mt-1 italic text-slate-700">"{ref.quote_text}"</p>
                        </div>
                      ))}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {analysis.decisions.length > 0 && (
              <div>
                <h3 className="text-sm font-semibold text-[#0F1E36]">Key Decisions</h3>
                <div className="mt-2 space-y-2">
                  {analysis.decisions.map((d, i) => (
                    <div
                      key={i}
                      className="flex items-start justify-between gap-3 rounded border border-emerald-200 bg-emerald-50/40 p-3"
                    >
                      <div>
                        <p className="text-xs font-semibold text-emerald-950">{d.decision}</p>
                        <p className="mt-0.5 text-xs text-slate-600">{d.context}</p>
                      </div>
                      <button
                        type="button"
                        onClick={() => onSeekAudio(d.start_seconds)}
                        className="inline-flex shrink-0 items-center gap-1 rounded bg-white px-2 py-0.5 text-xs font-medium text-blue-800 ring-1 ring-slate-200 tabular-nums"
                      >
                        <Play className="h-3 w-3" aria-hidden="true" />
                        {formatTimestamp(d.start_seconds)}
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {analysis.action_items.length > 0 && (
              <div>
                <h3 className="flex items-center gap-1.5 text-sm font-semibold text-[#0F1E36]">
                  <ClipboardList className="h-4 w-4 text-blue-700" aria-hidden="true" />
                  Action Items (Strictly Stated Owners & Deadlines)
                </h3>
                <div className="mt-2 space-y-2.5">
                  {analysis.action_items.map((item) => (
                    <div key={item.id} className="rounded border border-slate-200 p-3 text-xs">
                      <div className="flex items-start justify-between gap-2">
                        <p className="font-semibold text-slate-900">{item.description}</p>
                        <select
                          aria-label={`Action item status: ${item.description}`}
                          value={item.status}
                          onChange={(e) =>
                            onActionStatusChange(
                              item.id,
                              e.target.value as "open" | "in_progress" | "done"
                            )
                          }
                          className="rounded border border-slate-300 bg-white px-2 py-0.5 text-xs"
                        >
                          <option value="open">Open</option>
                          <option value="in_progress">In Progress</option>
                          <option value="done">Done</option>
                        </select>
                      </div>
                      <div className="mt-2 flex flex-wrap items-center gap-3 text-slate-600">
                        <span>
                          <strong>Owner:</strong>{" "}
                          <span
                            className={
                              item.responsible_party === "Not explicitly stated"
                                ? "italic text-amber-800"
                                : "text-slate-900"
                            }
                          >
                            {item.responsible_party}
                          </span>
                        </span>
                        <span>
                          <strong>Deadline:</strong>{" "}
                          <span
                            className={
                              item.deadline === "Not explicitly stated"
                                ? "italic text-amber-800"
                                : "text-slate-900"
                            }
                          >
                            {item.deadline}
                          </span>
                        </span>
                        {item.source_timestamp_seconds != null && (
                          <button
                            type="button"
                            onClick={() => onSeekAudio(item.source_timestamp_seconds!)}
                            className="inline-flex items-center gap-1 text-blue-700 hover:underline tabular-nums"
                          >
                            <Play className="h-3 w-3" aria-hidden="true" />
                            {formatTimestamp(item.source_timestamp_seconds)}
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {analysis.speaker_contributions.length > 0 && (
              <div>
                <h3 className="text-sm font-semibold text-[#0F1E36]">Speaker Contributions</h3>
                <div className="mt-2 space-y-2">
                  {analysis.speaker_contributions.map((sc, i) => (
                    <div key={i} className="rounded border border-slate-200 p-2.5 text-xs">
                      <p className="font-semibold text-[#0F1E36]">{sc.speaker_label}</p>
                      <p className="mt-0.5 text-slate-700">{sc.summary}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {analysis.uncertainty_indicators.length > 0 && (
              <div>
                <h3 className="text-sm font-semibold text-[#0F1E36]">Uncertainty Indicators</h3>
                <ul className="mt-2 space-y-2">
                  {analysis.uncertainty_indicators.map((u, i) => (
                    <li
                      key={i}
                      className="rounded border border-amber-200 bg-amber-50/50 p-2.5 text-xs"
                    >
                      <p className="font-semibold text-amber-950">{u.area}</p>
                      <p className="mt-0.5 text-amber-900">{u.reason}</p>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {analysis.chronological_overview.length === 0 &&
              importantPassages.length === 0 &&
              analysis.decisions.length === 0 &&
              analysis.action_items.length === 0 &&
              analysis.speaker_contributions.length === 0 &&
              analysis.uncertainty_indicators.length === 0 && (
                <p className="py-6 text-center text-sm text-slate-500">
                  No timeline events, decisions, or action items were extracted from this recording.
                </p>
              )}
          </>
        )}

        {activeTab === "inconsistencies" && (
          <div className="space-y-4">
            <div className="rounded-md border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700">
              <p className="font-semibold text-[#0F1E36]">
                Objective Statement Comparison Policy
              </p>
              <p className="mt-0.5">
                Potential inconsistencies compare two passages side by side and present plausible non-malicious explanations. VOICEBRIDGE never infers dishonesty, intent, or guilt.
              </p>
            </div>

            {inconsistencies.length === 0 ? (
              <p className="py-6 text-center text-sm text-slate-500">
                No potential statement inconsistencies flagged in this recording.
              </p>
            ) : (
              inconsistencies.map((inc) => {
                const passA = inc.source_references.find((r) => r.context_role === "passage_a");
                const passB = inc.source_references.find((r) => r.context_role === "passage_b");
                return (
                  <article
                    key={inc.id}
                    className="rounded-lg border border-amber-200 bg-white p-4 shadow-xs"
                  >
                    <div className="flex items-start gap-2">
                      <AlertTriangle
                        className="mt-0.5 h-4 w-4 shrink-0 text-amber-700"
                        aria-hidden="true"
                      />
                      <div>
                        <h3 className="text-sm font-semibold text-[#0F1E36]">{inc.title}</h3>
                        <p className="mt-1 text-xs leading-relaxed text-slate-700">
                          <strong>Why statements may differ:</strong> {inc.why_differs || inc.description}
                        </p>
                      </div>
                    </div>

                    <div className="mt-3 grid gap-3 md:grid-cols-2">
                      {[
                        { label: "Passage A", ref: passA },
                        { label: "Passage B", ref: passB },
                      ].map(({ label, ref }) =>
                        ref ? (
                          <div
                            key={label}
                            className="rounded border border-slate-200 bg-slate-50 p-3 text-xs"
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-bold text-[#0F1E36]">
                                {label} — {ref.speaker_label}
                              </span>
                              <button
                                type="button"
                                onClick={() => onSeekAudio(ref.start_seconds)}
                                className="inline-flex items-center gap-1 rounded bg-blue-50 px-2 py-0.5 font-semibold text-blue-800 tabular-nums hover:bg-blue-100"
                              >
                                <Play className="h-3 w-3" aria-hidden="true" />
                                {formatTimestamp(ref.start_seconds)}
                              </button>
                            </div>
                            <p className="mt-2 font-medium text-slate-900">"{ref.quote_text}"</p>
                            {ref.surrounding_context && (
                              <p className="mt-1.5 text-[11px] text-slate-500">
                                Context: {ref.surrounding_context}
                              </p>
                            )}
                          </div>
                        ) : null
                      )}
                    </div>

                    {inc.alternative_explanations.length > 0 && (
                      <div className="mt-3 rounded border border-slate-200 bg-blue-50/40 p-3 text-xs">
                        <p className="font-semibold text-[#0F1E36]">
                          Alternative Explanations to Consider:
                        </p>
                        <ul className="mt-1 list-disc space-y-1 pl-4 text-slate-700">
                          {inc.alternative_explanations.map((alt, i) => (
                            <li key={i}>{alt}</li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </article>
                );
              })
            )}
          </div>
        )}

        {activeTab === "search" && (
          <div>
            <search>
              <form onSubmit={runSearch} className="flex gap-2">
                <label htmlFor="recording-nl-search" className="visually-hidden">
                  Ask a natural-language question about this recording
                </label>
                <div className="relative flex-1">
                  <FileSearch
                    className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400"
                    aria-hidden="true"
                  />
                  <input
                    id="recording-nl-search"
                    type="search"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="Ask in natural language about this recording..."
                    className="w-full rounded border border-slate-300 py-2 pr-3 pl-9 text-sm"
                  />
                </div>
                <button
                  type="submit"
                  disabled={searching}
                  className="rounded bg-[#1D4ED8] px-4 py-2 text-sm font-medium text-white hover:bg-blue-800 disabled:opacity-60"
                >
                  {searching ? "Searching..." : "Search"}
                </button>
              </form>
            </search>

            {searchError && (
              <p role="alert" className="mt-3 text-xs text-red-700">
                {searchError}
              </p>
            )}

            {searchResult && (
              <div className="mt-4 space-y-3">
                <div className="rounded border border-slate-200 bg-slate-50 p-3 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-[#0F1E36]">
                      {searchResult.mode_used === "gemini_semantic"
                        ? "Gemini Semantic Search"
                        : "Keyword Search Fallback"}
                    </span>
                    <span className="text-slate-500">{searchResult.hits.length} match(es)</span>
                  </div>
                  <p className="mt-1 text-slate-700">{searchResult.answer_summary}</p>
                  {searchResult.error_detail && (
                    <div
                      role="alert"
                      className="mt-2 rounded border border-red-200 bg-red-50 px-2.5 py-1.5 text-red-900"
                    >
                      <p className="font-semibold">Gemini Semantic Search Error (Keyword Fallback Active):</p>
                      <p className="mt-0.5">{searchResult.error_detail}</p>
                    </div>
                  )}
                  {!searchResult.error_detail && searchResult.notice && (
                    <p className="mt-1 text-amber-800">{searchResult.notice}</p>
                  )}
                </div>

                {searchResult.hits.map((hit) => (
                  <div key={hit.segment_id} className="rounded border border-slate-200 p-3 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-[#0F1E36]">{hit.speaker_label}</span>
                      <button
                        type="button"
                        onClick={() => onSeekAudio(hit.start_seconds)}
                        className="inline-flex items-center gap-1 rounded bg-blue-50 px-2 py-0.5 font-semibold text-blue-800 tabular-nums hover:bg-blue-100"
                      >
                        <Play className="h-3 w-3" aria-hidden="true" />
                        Play {formatTimestamp(hit.start_seconds)}
                      </button>
                    </div>
                    <p className="mt-1.5 text-slate-900">{hit.text}</p>
                    <p className="mt-1 text-slate-500">Match reason: {hit.relevance_reason}</p>
                  </div>
                ))}
              </div>
            )}

            {!searchResult && (
              <div className="mt-6 rounded border border-dashed border-slate-200 p-6 text-center text-xs text-slate-500">
                <Search className="mx-auto mb-2 h-5 w-5 text-slate-400" aria-hidden="true" />
                Query any topic, time reference, decision, or commitment to jump straight to the matching audio timestamp.
              </div>
            )}
          </div>
        )}
      </div>
    </section>
  );
};
