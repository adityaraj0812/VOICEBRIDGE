"""Official Google Gemini API integration for audio transcription, structured analysis, and NL search."""

import json
from pathlib import Path
import random
import time
from typing import Any, Callable, Dict, List, Optional, Type, TypeVar

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel, ValidationError

from app.core.config import get_settings
from app.core.logging import logger
from app.schemas.analysis import (
    GeminiChunkTranscriptionResponse,
    GeminiStructuredAnalysis,
)
from app.schemas.search import GeminiSearchResponse

T = TypeVar("T", bound=BaseModel)


class GeminiConfigurationError(RuntimeError):
    """Raised when GEMINI_API_KEY is missing or invalid."""


class GeminiProcessingError(RuntimeError):
    """Raised when Gemini API calls fail or return an invalid schema."""


def _extract_json_text(response: Any) -> str:
    text = getattr(response, "text", None)
    if text:
        return text.strip()
    candidates = getattr(response, "candidates", None) or []
    for cand in candidates:
        content = getattr(cand, "content", None)
        parts = getattr(content, "parts", None) or []
        for part in parts:
            part_text = getattr(part, "text", None)
            if part_text:
                return part_text.strip()
    raise GeminiProcessingError("Gemini returned an empty response body.")


def _classify_gemini_error(exc: Exception, model_name: str) -> tuple[bool, bool, str]:
    """
    Classify a Gemini exception into (is_auth_error, is_retryable, readable_message).
    Non-retryable client/model errors (404 NOT_FOUND, 400 INVALID_ARGUMENT) fail fast.
    """
    status_code: Optional[int] = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    raw_msg = str(exc)
    msg_lower = raw_msg.lower()

    if (
        status_code in {401, 403}
        or "api_key" in msg_lower
        or "api key" in msg_lower
        or "permission_denied" in msg_lower
        or "unauthenticated" in msg_lower
    ):
        return (
            True,
            False,
            f"Gemini API authentication/permission error ({status_code or 'auth'}): {raw_msg}",
        )

    if status_code == 404 or "not_found" in msg_lower or "no longer available" in msg_lower:
        return (
            False,
            False,
            f"Gemini model '{model_name}' was not found or is unavailable (404): {raw_msg}. "
            "Check GEMINI_MODEL in backend/.env.",
        )

    if status_code == 400 or "invalid_argument" in msg_lower:
        return (
            False,
            False,
            f"Gemini rejected the request as invalid (400): {raw_msg}",
        )

    retryable_codes = {408, 429, 500, 502, 503, 504}
    retryable_terms = (
        "429",
        "resource_exhausted",
        "rate limit",
        "quota",
        "timeout",
        "timed out",
        "unavailable",
        "503",
        "500",
        "502",
        "504",
        "connection",
        "reset",
    )
    if status_code in retryable_codes or any(term in msg_lower for term in retryable_terms):
        label = "rate limit (429)" if (status_code == 429 or "429" in msg_lower or "resource_exhausted" in msg_lower) else f"transient error ({status_code or 'network'})"
        return (False, True, f"Gemini {label}: {raw_msg}")

    if isinstance(exc, genai_errors.ClientError):
        return (False, False, f"Gemini client error ({status_code or '4xx'}): {raw_msg}")

    return (False, True, f"Gemini error: {raw_msg}")


class GeminiService:
    """Backend-only wrapper around the official google-genai SDK."""

    def __init__(self) -> None:
        self.settings = get_settings()

    def _get_client(self) -> genai.Client:
        if not self.settings.is_gemini_configured:
            raise GeminiConfigurationError(
                "GEMINI_API_KEY is not configured on the backend. "
                "Add GEMINI_API_KEY to backend/.env and restart the backend service."
            )
        timeout_ms = max(10, self.settings.GEMINI_TIMEOUT_SECONDS) * 1000
        return genai.Client(
            api_key=self.settings.GEMINI_API_KEY.strip(),
            http_options=types.HttpOptions(timeout=timeout_ms),
        )

    def _with_retry(self, fn: Callable[[], Any], operation_name: str) -> Any:
        last_message = ""
        max_attempts = max(1, self.settings.GEMINI_MAX_RETRIES)
        model_name = self.settings.GEMINI_MODEL

        for attempt in range(1, max_attempts + 1):
            try:
                return fn()
            except (GeminiConfigurationError, GeminiProcessingError):
                raise
            except Exception as exc:
                is_auth, is_retryable, readable_msg = _classify_gemini_error(exc, model_name)
                if is_auth:
                    logger.error("Gemini %s authentication failure: %s", operation_name, readable_msg)
                    raise GeminiConfigurationError(readable_msg) from exc
                if not is_retryable:
                    logger.error("Gemini %s failed with non-retryable error: %s", operation_name, readable_msg)
                    raise GeminiProcessingError(readable_msg) from exc

                last_message = readable_msg
                if attempt < max_attempts:
                    wait_s = min(2 ** attempt, 12) + random.uniform(0.0, 0.5)
                    logger.warning(
                        "Gemini %s attempt %d/%d failed (%s). Retrying in %.1fs...",
                        operation_name,
                        attempt,
                        max_attempts,
                        readable_msg,
                        wait_s,
                    )
                    time.sleep(wait_s)
                else:
                    logger.error(
                        "Gemini %s exhausted %d attempts: %s",
                        operation_name,
                        max_attempts,
                        readable_msg,
                    )

        raise GeminiProcessingError(
            f"Gemini {operation_name} failed after {max_attempts} attempts: {last_message}"
        )

    def _validate_response(self, raw_json: str, schema_cls: Type[T]) -> T:
        cleaned = raw_json.strip()
        if cleaned.startswith("```"):
            lines = cleaned.splitlines()
            if lines and lines[0].strip().startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip().startswith("```"):
                lines = lines[:-1]
            cleaned = "\n".join(lines).strip()
        try:
            data = json.loads(cleaned)
            return schema_cls.model_validate(data)
        except (json.JSONDecodeError, ValidationError) as exc:
            raise GeminiProcessingError(
                f"Gemini structured output validation failed for {schema_cls.__name__}: {exc}"
            ) from exc

    def transcribe_audio_chunk(
        self,
        audio_path: Path,
        mime_type: str,
        chunk_index: int,
        chunk_duration_seconds: float,
    ) -> GeminiChunkTranscriptionResponse:
        """Transcribe an English audio chunk with timestamps and generic Speaker N labels."""
        client = self._get_client()

        prompt = (
            "You are a verbatim English audio transcription engine for an institutional evidence and governance platform.\n"
            f"Transcribe the entire audio segment (chunk #{chunk_index}, approximate duration {chunk_duration_seconds:.1f}s) accurately.\n"
            "STRICT RULES:\n"
            "1. Produce timestamped segments with start_seconds and end_seconds relative to the START OF THIS AUDIO FILE (starting at 0.0).\n"
            "2. Use generic speaker labels ONLY: 'Speaker 1', 'Speaker 2', 'Speaker 3', etc. NEVER invent personal names, ranks, or confidence scores.\n"
            "3. Transcribe verbatim English dialogue. Mark genuinely inaudible words as '[inaudible]' rather than guessing.\n"
            "4. Keep segments well-paced (typically 1-3 sentences per turn or speaker change).\n"
            "5. Return valid JSON matching the requested schema."
        )

        file_bytes = audio_path.read_bytes()
        use_inline = len(file_bytes) <= 15 * 1024 * 1024

        def _run():
            uploaded_file = None
            try:
                if use_inline:
                    audio_part = types.Part.from_bytes(data=file_bytes, mime_type=mime_type)
                else:
                    uploaded_file = client.files.upload(
                        file=str(audio_path),
                        config=types.UploadFileConfig(mime_type=mime_type),
                    )
                    audio_part = uploaded_file

                response = client.models.generate_content(
                    model=self.settings.GEMINI_MODEL,
                    contents=[audio_part, prompt],
                    config=types.GenerateContentConfig(
                        temperature=0.1,
                        response_mime_type="application/json",
                        response_schema=GeminiChunkTranscriptionResponse,
                    ),
                )
                return self._validate_response(_extract_json_text(response), GeminiChunkTranscriptionResponse)
            finally:
                if uploaded_file is not None:
                    try:
                        client.files.delete(name=uploaded_file.name)
                    except Exception:
                        pass

        return self._with_retry(_run, f"transcribe_chunk_{chunk_index}")

    def analyze_transcript(
        self,
        workspace_mode: str,
        recording_title: str,
        segments_payload: List[Dict[str, Any]],
    ) -> GeminiStructuredAnalysis:
        """Generate structured workspace-specific analysis grounded strictly in segment indices."""
        client = self._get_client()

        transcript_lines = []
        for seg in segments_payload:
            transcript_lines.append(
                f"[{seg['segment_index']}] ({seg['start_seconds']:.2f}s - {seg['end_seconds']:.2f}s) "
                f"{seg['speaker_label']}: {seg['text']}"
            )
        transcript_block = "\n".join(transcript_lines)

        mode_instructions = (
            "UNIFIED PRIVACY-FIRST ANALYSIS:\n"
            "- Do not assume the domain or purpose of the recording.\n"
            "- Produce a neutral executive summary, explicit source claims, AI interpretations (clearly separated from source claims), "
            "topics, important passages, chronological overview of events or times discussed (if any), speaker contributions, "
            "decisions and action items (if any), unresolved questions, potential inconsistencies, and uncertainty indicators.\n"
            "- CRITICAL ACCURACY & SAFETY RULES:\n"
            "  * For action_items, ONLY record a responsible_party (person or department) or deadline if EXPLICITLY stated in the transcript. "
            "If not explicitly stated, set responsible_party or deadline to 'Not explicitly stated'. NEVER invent missing owners or dates.\n"
            "  * NEVER conclude or imply that anyone is lying, guilty, deceptive, or legally liable.\n"
            "  * For every potential inconsistency, show both passages (passage_a and passage_b with exact segment_index, speaker_label, quote_text, surrounding_context, start_seconds, end_seconds), "
            "explain objectively why they may differ, and provide at least two plausible non-malicious alternative explanations "
            "(e.g., recall variation, ambiguous phrasing, differing reference points, partial observation)."
        )

        prompt = (
            "You are VOICEBRIDGE, a neutral audio analysis system.\n"
            f"Recording Title: {recording_title}\n"
            f"{mode_instructions}\n\n"
            "GROUNDING RULES:\n"
            "1. Reference ONLY actual segment_index numbers present in the transcript below.\n"
            "2. Separate explicit source_claims (what speakers actually stated) from ai_interpretations (analytical synthesis).\n"
            "3. Never invent speaker identities, confidence scores, or external facts.\n"
            "4. Return valid JSON matching the schema.\n\n"
            "TRANSCRIPT:\n"
            f"{transcript_block}"
        )

        def _run():
            response = client.models.generate_content(
                model=self.settings.GEMINI_MODEL,
                contents=[prompt],
                config=types.GenerateContentConfig(
                    temperature=0.15,
                    response_mime_type="application/json",
                    response_schema=GeminiStructuredAnalysis,
                ),
            )
            return self._validate_response(_extract_json_text(response), GeminiStructuredAnalysis)

        return self._with_retry(_run, "analyze_transcript")

    def semantic_search(
        self,
        query: str,
        segments_payload: List[Dict[str, Any]],
    ) -> GeminiSearchResponse:
        """Perform natural-language semantic search over transcript segments using Gemini."""
        client = self._get_client()

        transcript_lines = [
            f"[{seg['segment_index']}] ({seg['start_seconds']:.2f}s) {seg['speaker_label']}: {seg['text']}"
            for seg in segments_payload
        ]
        prompt = (
            "You are performing verifiable natural-language search over a timestamped transcript.\n"
            f"USER QUERY: {query}\n\n"
            "Return a concise factual answer_summary grounded strictly in the transcript, plus the matching segment_index entries "
            "with a brief relevance_reason explaining how each segment relates to the query.\n"
            "Only cite segment_index values that appear below. If nothing matches, return an empty matches list.\n\n"
            "TRANSCRIPT SEGMENTS:\n"
            + "\n".join(transcript_lines)
        )

        def _run():
            response = client.models.generate_content(
                model=self.settings.GEMINI_MODEL,
                contents=[prompt],
                config=types.GenerateContentConfig(
                    temperature=0.1,
                    response_mime_type="application/json",
                    response_schema=GeminiSearchResponse,
                ),
            )
            return self._validate_response(_extract_json_text(response), GeminiSearchResponse)

        return self._with_retry(_run, "semantic_search")
