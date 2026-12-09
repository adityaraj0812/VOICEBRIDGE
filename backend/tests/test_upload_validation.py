"""Tests for audio upload validation (extension, MIME, size, and magic bytes)."""

import wave
from io import BytesIO
import pytest

from app.services.audio_processor import (
    AudioValidationError,
    detect_audio_format_from_bytes,
    validate_audio_upload,
)


def _make_wav_bytes(duration_s: float = 0.5) -> bytes:
    buf = BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(b"\x00\x00" * int(16000 * duration_s))
    return buf.getvalue()


def test_detect_magic_bytes():
    wav_bytes = _make_wav_bytes()
    assert detect_audio_format_from_bytes(wav_bytes[:64]) == ".wav"

    mp3_id3 = b"ID3\x03\x00\x00\x00\x00\x00\x00\x00\x00\x00"
    assert detect_audio_format_from_bytes(mp3_id3) == ".mp3"

    mp3_sync = b"\xff\xfb\x90\x64" + b"\x00" * 16
    assert detect_audio_format_from_bytes(mp3_sync) == ".mp3"

    m4a_ftyp = b"\x00\x00\x00\x20ftypM4A \x00\x00\x00\x00"
    assert detect_audio_format_from_bytes(m4a_ftyp) == ".m4a"

    assert detect_audio_format_from_bytes(b"NOT_AUDIO_DATA_1234") is None


def test_validate_audio_upload_accepts_valid_wav_mp3_m4a():
    wav = _make_wav_bytes()
    ext, mime = validate_audio_upload("interview.wav", "audio/wav", wav[:64], len(wav), 10_000_000)
    assert ext == ".wav"
    assert mime == "audio/wav"

    mp3_hdr = b"ID3\x04\x00\x00\x00\x00\x00\x00" + b"\x00" * 16
    ext, mime = validate_audio_upload("briefing.mp3", "audio/mpeg", mp3_hdr, 4096, 10_000_000)
    assert ext == ".mp3"
    assert mime == "audio/mpeg"

    m4a_hdr = b"\x00\x00\x00\x1cftypM4A \x00\x00\x00\x00"
    ext, mime = validate_audio_upload("memo.m4a", "audio/mp4", m4a_hdr, 4096, 10_000_000)
    assert ext == ".m4a"
    assert mime == "audio/mp4"


def test_validate_audio_upload_rejects_bad_extension_size_and_spoofing():
    wav = _make_wav_bytes()

    with pytest.raises(AudioValidationError):
        validate_audio_upload("script.exe", "application/octet-stream", wav[:64], len(wav), 10_000_000)

    with pytest.raises(AudioValidationError):
        validate_audio_upload("empty.wav", "audio/wav", wav[:64], 0, 10_000_000)

    with pytest.raises(AudioValidationError):
        validate_audio_upload("huge.wav", "audio/wav", wav[:64], 50_000_000, 10_000_000)

    with pytest.raises(AudioValidationError):
        validate_audio_upload("spoofed.mp3", "audio/mpeg", wav[:64], len(wav), 10_000_000)

    with pytest.raises(AudioValidationError):
        validate_audio_upload("fake.wav", "audio/wav", b"PNG\x89\x50\x4e\x47\x0d\x0a\x1a\x0a\x00\x00", 1024, 10_000_000)
