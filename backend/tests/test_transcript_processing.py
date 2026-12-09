"""Tests for overlap deduplication and speaker label normalization."""

from app.services.transcript_processor import (
    RawChunkSegment,
    merge_chunk_segments,
    normalize_speaker_label,
)


def test_speaker_normalization_never_invents_identities():
    cache = {}
    assert normalize_speaker_label("speaker 1", cache) == "Speaker 1"
    assert normalize_speaker_label("SPEAKER  2", cache) == "Speaker 2"
    lbl = normalize_speaker_label("Unknown Male", cache)
    assert lbl.startswith("Speaker ")
    assert normalize_speaker_label("unknown male", cache) == lbl


def test_overlap_deduplication_removes_duplicate_boundary_utterance():
    raw = [
        RawChunkSegment(0, 0.0, 382.0, 390.0, "Speaker 1", "We checked the north perimeter gate at ten fifteen."),
        RawChunkSegment(1, 380.0, 2.2, 10.0, "Speaker 1", "We checked the north perimeter gate at ten fifteen."),
        RawChunkSegment(1, 380.0, 11.0, 17.5, "Speaker 2", "And then we walked toward loading bay three."),
    ]
    merged = merge_chunk_segments(raw, total_duration_seconds=450.0, overlap_seconds=15.0)
    assert len(merged) == 2
    assert merged[0].text == "We checked the north perimeter gate at ten fifteen."
    assert merged[1].text == "And then we walked toward loading bay three."
    assert [s.segment_index for s in merged] == [0, 1]
