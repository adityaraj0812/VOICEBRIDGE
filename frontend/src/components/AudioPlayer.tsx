import React, { useEffect, useRef, useState } from "react";
import { Pause, Play, RotateCcw, RotateCw, Volume2 } from "lucide-react";
import { api } from "../api/client";
import type { TranscriptSegment } from "../types";
import { formatTimestamp } from "../utils/format";

interface AudioPlayerProps {
  recordingId: string;
  durationHint: number;
  segments: TranscriptSegment[];
  seekCommand: { seconds: number; nonce: number } | null;
  onTimeUpdate: (seconds: number) => void;
}

export const AudioPlayer: React.FC<AudioPlayerProps> = ({
  recordingId,
  durationHint,
  segments,
  seekCommand,
  onTimeUpdate,
}) => {
  const audioRef = useRef<HTMLAudioElement>(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(durationHint || 0);
  const [playbackRate, setPlaybackRate] = useState(1);
  const [audioError, setAudioError] = useState<string | null>(null);

  const srcUrl = api.audioUrl(recordingId);

  useEffect(() => {
    setIsPlaying(false);
    setCurrentTime(0);
    setDuration(durationHint || 0);
    setAudioError(null);
  }, [recordingId, durationHint]);

  useEffect(() => {
    if (!seekCommand || !audioRef.current) return;
    const audio = audioRef.current;
    const target = Math.max(0, seekCommand.seconds);
    audio.currentTime = target;
    setCurrentTime(target);
    onTimeUpdate(target);
    audio
      .play()
      .then(() => setIsPlaying(true))
      .catch(() => setIsPlaying(false));
  }, [seekCommand]);

  const togglePlay = () => {
    const audio = audioRef.current;
    if (!audio) return;
    if (audio.paused) {
      audio
        .play()
        .then(() => setIsPlaying(true))
        .catch(() => setAudioError("Unable to play audio stream in this browser."));
    } else {
      audio.pause();
      setIsPlaying(false);
    }
  };

  const seekTo = (secs: number) => {
    const audio = audioRef.current;
    if (!audio) return;
    const clamped = Math.max(0, Math.min(secs, duration || secs));
    audio.currentTime = clamped;
    setCurrentTime(clamped);
    onTimeUpdate(clamped);
  };

  const changeRate = (rate: number) => {
    setPlaybackRate(rate);
    if (audioRef.current) {
      audioRef.current.playbackRate = rate;
    }
  };

  const effectiveDuration = duration > 0 ? duration : durationHint || 1;
  const progressPct = Math.min(100, (currentTime / effectiveDuration) * 100);

  return (
    <section
      aria-label="Original Audio Player"
      className="rounded-lg border border-slate-200 bg-white p-4 shadow-xs"
    >
      <audio
        ref={audioRef}
        src={srcUrl}
        preload="metadata"
        onLoadedMetadata={(e) => {
          const d = e.currentTarget.duration;
          if (Number.isFinite(d) && d > 0) setDuration(d);
        }}
        onTimeUpdate={(e) => {
          const t = e.currentTarget.currentTime;
          setCurrentTime(t);
          onTimeUpdate(t);
        }}
        onEnded={() => setIsPlaying(false)}
        onPause={() => setIsPlaying(false)}
        onPlay={() => setIsPlaying(true)}
        onError={() => setAudioError("Failed to load original audio stream.")}
      />

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={togglePlay}
            aria-label={isPlaying ? "Pause original audio" : "Play original audio"}
            className="inline-flex h-10 w-10 items-center justify-center rounded-full bg-[#0F1E36] text-white hover:bg-[#172e52]"
          >
            {isPlaying ? (
              <Pause className="h-4 w-4" aria-hidden="true" />
            ) : (
              <Play className="ml-0.5 h-4 w-4" aria-hidden="true" />
            )}
          </button>

          <button
            type="button"
            onClick={() => seekTo(currentTime - 10)}
            aria-label="Rewind 10 seconds"
            className="inline-flex items-center gap-1 rounded border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            10s
          </button>

          <button
            type="button"
            onClick={() => seekTo(currentTime + 10)}
            aria-label="Forward 10 seconds"
            className="inline-flex items-center gap-1 rounded border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            10s
            <RotateCw className="h-3.5 w-3.5" aria-hidden="true" />
          </button>

          <div className="ml-2 flex items-center gap-1.5 text-sm font-medium text-slate-800 tabular-nums">
            <Volume2 className="h-4 w-4 text-slate-500" aria-hidden="true" />
            <span>{formatTimestamp(currentTime)}</span>
            <span className="text-slate-400">/</span>
            <span className="text-slate-500">{formatTimestamp(effectiveDuration)}</span>
          </div>
        </div>

        <div className="flex items-center gap-1.5">
          <span className="text-xs font-medium text-slate-500">Speed:</span>
          {[0.75, 1, 1.25, 1.5].map((r) => (
            <button
              key={r}
              type="button"
              onClick={() => changeRate(r)}
              aria-pressed={playbackRate === r}
              className={`rounded px-2 py-1 text-xs font-medium tabular-nums ${
                playbackRate === r
                  ? "bg-[#1D4ED8] text-white"
                  : "border border-slate-200 text-slate-700 hover:bg-slate-50"
              }`}
            >
              {r}x
            </button>
          ))}
        </div>
      </div>

      <div className="mt-3">
        <label htmlFor={`seek-${recordingId}`} className="visually-hidden">
          Audio playback timeline position
        </label>
        <input
          id={`seek-${recordingId}`}
          type="range"
          min={0}
          max={effectiveDuration}
          step={0.1}
          value={currentTime}
          onChange={(e) => seekTo(parseFloat(e.target.value))}
          className="h-2 w-full cursor-pointer accent-[#1D4ED8]"
        />
        <div className="relative mt-1 h-2 w-full overflow-hidden rounded bg-slate-100" aria-hidden="true">
          <div
            className="h-full bg-blue-600/25 transition-[width] duration-75"
            style={{ width: `${progressPct}%` }}
          />
          {segments.map((seg) => {
            const left = Math.min(99, (seg.start_seconds / effectiveDuration) * 100);
            return (
              <span
                key={seg.id}
                className="absolute top-0 bottom-0 w-0.5 bg-slate-400/70"
                style={{ left: `${left}%` }}
              />
            );
          })}
        </div>
      </div>

      {audioError && (
        <p role="alert" className="mt-2 text-xs font-medium text-red-700">
          {audioError}
        </p>
      )}
    </section>
  );
};
