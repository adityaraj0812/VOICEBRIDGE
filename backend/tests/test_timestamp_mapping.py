"""Tests for chunk windowing and global timestamp mapping."""

from pathlib import Path
import tempfile
import wave

from app.services.audio_processor import compute_chunk_windows, prepare_audio_chunks
from app.services.transcript_processor import RawChunkSegment, merge_chunk_segments


def test_compute_chunk_windows_with_overlap():
    windows = compute_chunk_windows(duration_seconds=1000.0, chunk_seconds=400, overlap_seconds=20)
    assert windows[0] == (0.0, 400.0)
    assert windows[1] == (380.0, 780.0)
    assert windows[2] == (760.0, 1000.0)
    assert len(windows) == 3


def test_prepare_audio_chunks_slices_long_wav():
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        wav_path = tmp_path / "long_test.wav"
        sr = 8000
        duration = 25.0
        with wave.open(str(wav_path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(b"\x01\x00" * int(sr * duration))

        chunks = prepare_audio_chunks(
            source_path=wav_path,
            mime_type="audio/wav",
            duration_seconds=duration,
            work_dir=tmp_path / "chunks",
            chunk_seconds=10,
            overlap_seconds=2,
        )
        assert len(chunks) == 3
        assert chunks[0].start_offset_seconds == 0.0
        assert chunks[1].start_offset_seconds == 8.0
        assert chunks[2].start_offset_seconds == 16.0
        assert chunks[2].end_offset_seconds == 25.0
        for c in chunks:
            assert c.file_path.exists()


def test_global_timestamp_mapping_and_clamping():
    raw = [
        RawChunkSegment(0, 0.0, 5.0, 9.5, "Speaker 1", "Opening statement at gate."),
        RawChunkSegment(1, 380.0, 12.0, 18.0, "Speaker 2", "Follow-up response near bay three."),
        RawChunkSegment(1, 380.0, 40.0, 50.0, "Speaker 1", "Final confirmation."),
    ]
    merged = merge_chunk_segments(raw, total_duration_seconds=425.0, overlap_seconds=15.0)
    assert len(merged) == 3
    assert merged[0].start_seconds == 5.0
    assert merged[1].start_seconds == 392.0
    assert merged[1].end_seconds == 398.0
    assert merged[2].start_seconds == 420.0
    assert merged[2].end_seconds == 425.0
