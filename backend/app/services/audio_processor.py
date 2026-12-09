"""Audio validation, metadata extraction, and overlapping chunk generation."""

from dataclasses import dataclass
from pathlib import Path
import shutil
import subprocess
from typing import List, Optional, Tuple
import wave

from mutagen import File as MutagenFile

from app.core.logging import logger

ALLOWED_EXTENSIONS = {".mp3", ".wav", ".m4a"}
ALLOWED_MIME_TYPES = {
    "audio/mpeg",
    "audio/mp3",
    "audio/wav",
    "audio/x-wav",
    "audio/wave",
    "audio/mp4",
    "audio/x-m4a",
    "audio/m4a",
    "audio/aac",
    "application/octet-stream",
}


class AudioValidationError(ValueError):
    """Raised when an uploaded audio file fails format, magic-byte, or size validation."""


@dataclass
class AudioMetadata:
    mime_type: str
    extension: str
    file_size_bytes: int
    duration_seconds: float
    sample_rate: Optional[int]
    channels: Optional[int]


@dataclass
class AudioChunk:
    chunk_index: int
    start_offset_seconds: float
    end_offset_seconds: float
    file_path: Path
    mime_type: str
    is_temporary: bool = False


def detect_audio_format_from_bytes(header: bytes) -> Optional[str]:
    """Inspect magic bytes to confirm actual container format (.wav, .mp3, .m4a)."""
    if len(header) < 12:
        return None
    if header[:4] == b"RIFF" and header[8:12] == b"WAVE":
        return ".wav"
    if header[:3] == b"ID3":
        return ".mp3"
    if header[0] == 0xFF and (header[1] & 0xE0) == 0xE0:
        return ".mp3"
    if header[4:8] == b"ftyp":
        return ".m4a"
    return None


def canonical_mime_for_extension(ext: str) -> str:
    ext = ext.lower()
    if ext == ".wav":
        return "audio/wav"
    if ext == ".mp3":
        return "audio/mpeg"
    if ext == ".m4a":
        return "audio/mp4"
    return "application/octet-stream"


def validate_audio_upload(
    filename: str,
    content_type: Optional[str],
    header_bytes: bytes,
    file_size_bytes: int,
    max_size_bytes: int,
) -> Tuple[str, str]:
    """
    Validate extension, MIME type, file size, and magic bytes.
    Returns (normalized_extension, canonical_mime_type).
    """
    if not filename:
        raise AudioValidationError("Missing audio filename.")

    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise AudioValidationError(
            f"Unsupported file extension '{ext or 'none'}'. Accepted formats: MP3, WAV, M4A."
        )

    if file_size_bytes <= 0:
        raise AudioValidationError("Uploaded audio file is empty.")

    if file_size_bytes > max_size_bytes:
        max_mb = max_size_bytes // (1024 * 1024)
        raise AudioValidationError(
            f"File size ({file_size_bytes / (1024 * 1024):.1f} MB) exceeds the {max_mb} MB upload limit."
        )

    if content_type and content_type.lower() not in ALLOWED_MIME_TYPES:
        raise AudioValidationError(
            f"Unsupported MIME type '{content_type}'. Accepted audio types: MP3, WAV, M4A."
        )

    detected_ext = detect_audio_format_from_bytes(header_bytes)
    if detected_ext is None:
        raise AudioValidationError(
            "File header failed audio signature validation. Ensure the file is a valid MP3, WAV, or M4A recording."
        )
    if detected_ext != ext:
        raise AudioValidationError(
            f"File extension '{ext}' does not match detected audio container '{detected_ext}'."
        )

    return ext, canonical_mime_for_extension(ext)


def extract_audio_metadata(file_path: Path, ext: str) -> AudioMetadata:
    """Extract duration, sample rate, and channels from WAV, MP3, or M4A."""
    file_size = file_path.stat().st_size
    mime_type = canonical_mime_for_extension(ext)
    duration = 0.0
    sample_rate: Optional[int] = None
    channels: Optional[int] = None

    if ext == ".wav":
        try:
            with wave.open(str(file_path), "rb") as wf:
                frames = wf.getnframes()
                rate = wf.getframerate()
                channels = wf.getnchannels()
                sample_rate = rate
                if rate > 0:
                    duration = round(frames / float(rate), 3)
                return AudioMetadata(
                    mime_type=mime_type,
                    extension=ext,
                    file_size_bytes=file_size,
                    duration_seconds=duration,
                    sample_rate=sample_rate,
                    channels=channels,
                )
        except Exception as exc:
            logger.warning("wave inspection failed for %s: %s", file_path, exc)

    try:
        audio = MutagenFile(str(file_path))
        if audio is not None and audio.info is not None:
            duration = round(float(getattr(audio.info, "length", 0.0) or 0.0), 3)
            sample_rate = getattr(audio.info, "sample_rate", None)
            channels = getattr(audio.info, "channels", None)
    except Exception as exc:
        logger.warning("Mutagen metadata inspection failed for %s: %s", file_path, exc)

    if duration <= 0.0 and shutil.which("afinfo"):
        try:
            res = subprocess.run(
                ["afinfo", str(file_path)],
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            for line in res.stdout.splitlines():
                if "estimated duration:" in line.lower():
                    val = line.split(":")[1].strip().split()[0]
                    duration = round(float(val), 3)
        except Exception as exc:
            logger.warning("afinfo fallback failed: %s", exc)

    return AudioMetadata(
        mime_type=mime_type,
        extension=ext,
        file_size_bytes=file_size,
        duration_seconds=duration,
        sample_rate=sample_rate,
        channels=channels,
    )


def compute_chunk_windows(
    duration_seconds: float,
    chunk_seconds: int = 480,
    overlap_seconds: int = 15,
) -> List[Tuple[float, float]]:
    """
    Compute overlapping [start, end] time windows covering [0, duration_seconds].
    Guarantees forward progress even if overlap >= chunk_seconds by clamping overlap.
    """
    if duration_seconds <= 0:
        return [(0.0, 0.0)]
    if duration_seconds <= chunk_seconds:
        return [(0.0, round(duration_seconds, 3))]

    safe_overlap = min(max(overlap_seconds, 0), max(chunk_seconds // 4, 1))
    step = max(chunk_seconds - safe_overlap, 1)
    windows: List[Tuple[float, float]] = []
    start = 0.0
    while start < duration_seconds:
        end = min(start + chunk_seconds, duration_seconds)
        windows.append((round(start, 3), round(end, 3)))
        if end >= duration_seconds:
            break
        start += step
    return windows


def _convert_to_wav(source_path: Path, dest_wav: Path) -> Path:
    """Convert MP3 or M4A to 16kHz mono PCM WAV for sample-accurate chunking."""
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        cmd = [
            ffmpeg,
            "-y",
            "-i",
            str(source_path),
            "-ac",
            "1",
            "-ar",
            "16000",
            "-f",
            "wav",
            str(dest_wav),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=180, check=False)
        if res.returncode == 0 and dest_wav.exists():
            return dest_wav
        raise RuntimeError(f"ffmpeg conversion failed: {res.stderr.strip()}")

    afconvert = shutil.which("afconvert")
    if afconvert:
        cmd = [
            afconvert,
            "-f",
            "WAVE",
            "-d",
            "LEI16@16000",
            "-c",
            "1",
            str(source_path),
            str(dest_wav),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=180, check=False)
        if res.returncode == 0 and dest_wav.exists():
            return dest_wav
        raise RuntimeError(f"afconvert conversion failed: {res.stderr.strip()}")

    raise RuntimeError(
        "Audio chunking for long MP3/M4A files requires ffmpeg or macOS afconvert on PATH."
    )


def prepare_audio_chunks(
    source_path: Path,
    mime_type: str,
    duration_seconds: float,
    work_dir: Path,
    chunk_seconds: int = 480,
    overlap_seconds: int = 15,
) -> List[AudioChunk]:
    """
    Prepare one or more overlapping audio chunks for Gemini transcription.
    Preserves the original file untouched.
    """
    windows = compute_chunk_windows(duration_seconds, chunk_seconds, overlap_seconds)
    if len(windows) <= 1:
        return [
            AudioChunk(
                chunk_index=0,
                start_offset_seconds=0.0,
                end_offset_seconds=round(duration_seconds, 3),
                file_path=source_path,
                mime_type=mime_type,
                is_temporary=False,
            )
        ]

    work_dir.mkdir(parents=True, exist_ok=True)
    wav_source = source_path
    temp_converted: Optional[Path] = None

    if source_path.suffix.lower() != ".wav":
        temp_converted = work_dir / "normalized_full.wav"
        wav_source = _convert_to_wav(source_path, temp_converted)

    chunks: List[AudioChunk] = []
    with wave.open(str(wav_source), "rb") as wf:
        params = wf.getparams()
        rate = params.framerate
        total_frames = params.nframes
        for idx, (start_s, end_s) in enumerate(windows):
            start_frame = min(int(start_s * rate), total_frames)
            end_frame = min(int(end_s * rate), total_frames)
            count = max(end_frame - start_frame, 0)
            wf.setpos(start_frame)
            frames = wf.readframes(count)
            chunk_path = work_dir / f"chunk_{idx:03d}.wav"
            with wave.open(str(chunk_path), "wb") as out_wf:
                out_wf.setparams(params)
                out_wf.writeframes(frames)
            chunks.append(
                AudioChunk(
                    chunk_index=idx,
                    start_offset_seconds=start_s,
                    end_offset_seconds=end_s,
                    file_path=chunk_path,
                    mime_type="audio/wav",
                    is_temporary=True,
                )
            )

    if temp_converted and temp_converted.exists():
        temp_converted.unlink()

    return chunks
