"""Transcript global timestamp mapping, overlap deduplication, and speaker normalization."""

from dataclasses import dataclass
from difflib import SequenceMatcher
import re
from typing import Dict, List


@dataclass
class RawChunkSegment:
    chunk_index: int
    chunk_offset_seconds: float
    local_start_seconds: float
    local_end_seconds: float
    speaker_label: str
    text: str


@dataclass
class MergedSegment:
    segment_index: int
    chunk_index: int
    start_seconds: float
    end_seconds: float
    speaker_label: str
    text: str


_SPEAKER_NAME_RE = re.compile(r"^\s*speaker\s*(\d+)\s*$", re.IGNORECASE)


def normalize_speaker_label(raw_label: str, mapping_cache: Dict[str, str]) -> str:
    """
    Normalize speaker labels to canonical 'Speaker N' labels.
    Never invents personal names or identities.
    """
    cleaned = " ".join((raw_label or "").strip().split())
    if not cleaned:
        cleaned = "Speaker 1"

    m = _SPEAKER_NAME_RE.match(cleaned)
    if m:
        canonical = f"Speaker {int(m.group(1))}"
        mapping_cache.setdefault(cleaned.lower(), canonical)
        return canonical

    key = cleaned.lower()
    if key in mapping_cache:
        return mapping_cache[key]

    next_num = len(mapping_cache) + 1
    canonical = f"Speaker {next_num}"
    mapping_cache[key] = canonical
    return canonical


def _normalize_text(text: str) -> str:
    return re.sub(r"[^a-z0-9\s]", "", text.lower()).strip()


def _is_duplicate_overlap(
    candidate_text: str,
    candidate_start: float,
    existing_tail: List[MergedSegment],
    overlap_window_seconds: float,
) -> bool:
    """Detect whether a segment near the chunk boundary duplicates an already merged segment."""
    norm_cand = _normalize_text(candidate_text)
    if not norm_cand:
        return True

    for prev in existing_tail:
        if abs(candidate_start - prev.start_seconds) > max(overlap_window_seconds, 15.0):
            continue
        norm_prev = _normalize_text(prev.text)
        if not norm_prev:
            continue
        if norm_cand == norm_prev:
            return True
        if len(norm_cand) >= 12 and (norm_cand in norm_prev or norm_prev in norm_cand):
            return True
        ratio = SequenceMatcher(None, norm_cand, norm_prev).ratio()
        if ratio >= 0.78:
            return True
    return False


def merge_chunk_segments(
    raw_segments: List[RawChunkSegment],
    total_duration_seconds: float,
    overlap_seconds: float = 15.0,
) -> List[MergedSegment]:
    """
    Convert chunk-local timestamps to global recording timestamps,
    preserve monotonic ordering, and deduplicate overlapping passages across chunks.
    """
    speaker_cache: Dict[str, str] = {}
    merged: List[MergedSegment] = []

    sorted_raw = sorted(
        raw_segments,
        key=lambda s: (s.chunk_offset_seconds + s.local_start_seconds, s.chunk_index),
    )

    for item in sorted_raw:
        text = " ".join(item.text.strip().split())
        if not text:
            continue

        global_start = round(max(0.0, item.chunk_offset_seconds + item.local_start_seconds), 2)
        global_end = round(max(global_start, item.chunk_offset_seconds + item.local_end_seconds), 2)
        if total_duration_seconds > 0:
            global_start = min(global_start, round(total_duration_seconds, 2))
            global_end = min(global_end, round(total_duration_seconds, 2))

        if item.chunk_index > 0 and merged:
            recent_tail = merged[-8:]
            if _is_duplicate_overlap(text, global_start, recent_tail, overlap_seconds):
                continue

        speaker_label = normalize_speaker_label(item.speaker_label, speaker_cache)
        merged.append(
            MergedSegment(
                segment_index=len(merged),
                chunk_index=item.chunk_index,
                start_seconds=global_start,
                end_seconds=global_end,
                speaker_label=speaker_label,
                text=text,
            )
        )

    return merged
