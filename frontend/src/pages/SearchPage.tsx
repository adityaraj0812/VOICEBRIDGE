import React, { useEffect, useState } from "react";
import { FileSearch, Play, Search } from "lucide-react";
import { api } from "../api/client";
import type { AppRoute } from "../components/Layout";
import type { SearchResponse } from "../types";
import { formatTimestamp } from "../utils/format";

interface SearchPageProps {
  onNavigate: (r: AppRoute) => void;
}

export const SearchPage: React.FC<SearchPageProps> = ({ onNavigate }) => {
  const [query, setQuery] = useState("");
  const [useAi, setUseAi] = useState(true);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<SearchResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    document.title = "Intelligent Search | VOICEBRIDGE";
  }, []);

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.search({
        query: query.trim(),
        use_ai: useAi,
      });
      setResult(res);
    } catch (err: any) {
      setError(err.message || "Search failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <h1 id="main-heading" tabIndex={-1} className="text-2xl font-bold text-[#0F1E36]">
          Intelligent Transcript Search
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Run natural-language queries across your recordings. Every match links directly to its speaker label and playable audio timestamp.
        </p>
      </div>

      <search>
        <form
          onSubmit={handleSearch}
          className="space-y-4 rounded-lg border border-slate-200 bg-white p-5 shadow-xs"
        >
          <div className="flex flex-col gap-3 sm:flex-row">
            <label htmlFor="global-search-input" className="visually-hidden">
              Search query across recordings
            </label>
            <div className="relative flex-1">
              <FileSearch
                className="pointer-events-none absolute top-3 left-3 h-4 w-4 text-slate-400"
                aria-hidden="true"
              />
              <input
                id="global-search-input"
                type="search"
                required
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Ask a natural-language question or search for keywords..."
                className="w-full rounded border border-slate-300 py-2.5 pr-3 pl-9 text-sm"
              />
            </div>
            <button
              type="submit"
              disabled={loading}
              className="rounded bg-[#0F1E36] px-6 py-2.5 text-sm font-semibold text-white hover:bg-[#172e52] disabled:opacity-60"
            >
              {loading ? "Searching..." : "Search"}
            </button>
          </div>

          <div className="flex items-center justify-end text-xs text-slate-700">
            <label className="inline-flex items-center gap-2 font-medium">
              <input
                type="checkbox"
                checked={useAi}
                onChange={(e) => setUseAi(e.target.checked)}
                className="h-4 w-4 accent-[#1D4ED8]"
              />
              Use Gemini Semantic Search when configured
            </label>
          </div>
        </form>
      </search>

      {error && (
        <div role="alert" className="rounded border border-red-200 bg-red-50 p-3 text-xs text-red-800">
          {error}
        </div>
      )}

      {result && (
        <div className="space-y-4">
          <div className="rounded-lg border border-slate-200 bg-white p-4 shadow-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-bold uppercase tracking-wider text-[#0F1E36]">
                {result.mode_used === "gemini_semantic"
                  ? "Gemini Semantic Search Results"
                  : "Deterministic Keyword Matches"}
              </span>
              <span className="text-xs text-slate-500">{result.hits.length} result(s)</span>
            </div>
            <p className="mt-1.5 text-sm text-slate-800">{result.answer_summary}</p>
            {result.error_detail && (
              <div
                role="alert"
                className="mt-2 rounded border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-900"
              >
                <p className="font-semibold">Gemini Semantic Search Error (Using Keyword Fallback):</p>
                <p className="mt-0.5">{result.error_detail}</p>
              </div>
            )}
            {!result.error_detail && result.notice && (
              <p className="mt-2 rounded bg-amber-50 px-2.5 py-1.5 text-xs text-amber-900">
                {result.notice}
              </p>
            )}
          </div>

          <div className="space-y-3">
            {result.hits.map((hit) => (
              <article
                key={hit.segment_id}
                className="rounded-lg border border-slate-200 bg-white p-4 shadow-xs"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-sm font-semibold text-[#0F1E36]">
                    {hit.recording_title}
                  </span>
                  <button
                    type="button"
                    onClick={() =>
                      onNavigate({
                        name: "analysis",
                        recordingId: hit.recording_id,
                        initialSeek: hit.start_seconds,
                      })
                    }
                    className="inline-flex items-center gap-1.5 rounded bg-[#1D4ED8] px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-800 tabular-nums"
                  >
                    <Play className="h-3.5 w-3.5" aria-hidden="true" />
                    Play at {formatTimestamp(hit.start_seconds)}
                  </button>
                </div>

                <p className="mt-2 text-xs font-semibold text-slate-600">
                  {hit.speaker_label} • [{formatTimestamp(hit.start_seconds)} –{" "}
                  {formatTimestamp(hit.end_seconds)}]
                </p>
                <p className="mt-1 text-sm text-slate-900">{hit.text}</p>
                <p className="mt-1.5 text-xs text-slate-500">
                  Relevance: {hit.relevance_reason}
                </p>
              </article>
            ))}
          </div>
        </div>
      )}

      {!result && (
        <div className="rounded-lg border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500">
          <Search className="mx-auto mb-2 h-6 w-6 text-slate-400" aria-hidden="true" />
          Search across your transcripts by topic, question, or keyword to jump straight to the matching audio timestamp.
        </div>
      )}
    </div>
  );
};
