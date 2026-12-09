"""Natural-language search over transcript segments using Gemini semantic search + lexical ranking."""

import re
from typing import Dict, List, Optional, Tuple

from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.logging import logger
from app.models.domain import Recording, TranscriptSegment, Workspace
from app.schemas.search import SearchHitOut, SearchResponseOut
from app.services.gemini_service import (
    GeminiConfigurationError,
    GeminiProcessingError,
    GeminiService,
)


def _tokenize(text: str) -> List[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if len(t) > 1]


def _lexical_score(query_tokens: List[str], query_lower: str, text: str) -> float:
    text_lower = text.lower()
    if not query_tokens:
        return 0.0
    score = 0.0
    if query_lower in text_lower:
        score += 3.0
    text_tokens = set(_tokenize(text_lower))
    matched = sum(1 for qt in query_tokens if qt in text_tokens)
    score += matched / len(query_tokens)
    return round(score, 3)


def execute_search(
    db: Session,
    query: str,
    recording_id: Optional[str] = None,
    workspace_mode: Optional[str] = None,
    use_ai: bool = True,
) -> SearchResponseOut:
    """
    Search transcript segments for a recording or across a workspace.
    Uses Gemini structured semantic search when configured and requested,
    and clearly labels lexical fallback when Gemini is unconfigured or bypassed.
    """
    stmt = (
        db.query(TranscriptSegment)
        .join(Recording, TranscriptSegment.recording_id == Recording.id)
        .join(Workspace, Recording.workspace_id == Workspace.id)
        .options(
            joinedload(TranscriptSegment.speaker),
            joinedload(TranscriptSegment.recording).joinedload(Recording.workspace),
        )
        .filter(Recording.is_deleted.is_(False))
    )
    if recording_id:
        stmt = stmt.filter(Recording.id == recording_id)

    segments: List[TranscriptSegment] = stmt.order_by(
        Recording.created_at.desc(), TranscriptSegment.segment_index.asc()
    ).all()

    if not segments:
        return SearchResponseOut(
            query=query,
            mode_used="lexical_fallback",
            answer_summary="No transcript segments matched the selected scope.",
            hits=[],
        )

    settings = get_settings()
    query_tokens = _tokenize(query)
    query_lower = query.strip().lower()

    scored_candidates: List[Tuple[float, TranscriptSegment]] = []
    for seg in segments:
        sc = _lexical_score(query_tokens, query_lower, seg.text)
        scored_candidates.append((sc, seg))

    error_detail: Optional[str] = None
    notice: Optional[str] = None

    if use_ai and settings.is_gemini_configured:
        if recording_id:
            ai_pool = segments[:250]
        else:
            sorted_pool = sorted(scored_candidates, key=lambda x: x[0], reverse=True)
            ai_pool = [seg for sc, seg in sorted_pool[:150]]

        idx_map: Dict[int, TranscriptSegment] = {}
        payload = []
        for local_idx, seg in enumerate(ai_pool):
            idx_map[local_idx] = seg
            payload.append(
                {
                    "segment_index": local_idx,
                    "start_seconds": seg.start_seconds,
                    "end_seconds": seg.end_seconds,
                    "speaker_label": seg.speaker.display_label if seg.speaker else "Speaker",
                    "text": seg.text,
                }
            )

        try:
            gemini_res = GeminiService().semantic_search(query=query, segments_payload=payload)
            hits: List[SearchHitOut] = []
            seen_ids = set()
            for rank, match in enumerate(gemini_res.matches):
                seg = idx_map.get(match.segment_index)
                if not seg or seg.id in seen_ids:
                    continue
                seen_ids.add(seg.id)
                rec = seg.recording
                hits.append(
                    SearchHitOut(
                        recording_id=rec.id,
                        recording_title=rec.title,
                        workspace_mode=rec.workspace.mode,
                        is_demo=rec.is_demo,
                        segment_id=seg.id,
                        segment_index=seg.segment_index,
                        speaker_label=seg.speaker.display_label if seg.speaker else "Speaker",
                        start_seconds=seg.start_seconds,
                        end_seconds=seg.end_seconds,
                        text=seg.text,
                        relevance_reason=match.relevance_reason,
                        score=round(max(0.5, 1.0 - rank * 0.05), 3),
                    )
                )
            return SearchResponseOut(
                query=query,
                mode_used="gemini_semantic",
                answer_summary=gemini_res.answer_summary or f"Found {len(hits)} relevant passage(s).",
                hits=hits,
            )
        except (GeminiConfigurationError, GeminiProcessingError) as exc:
            logger.warning("Gemini semantic search unavailable, falling back to lexical search: %s", exc)
            error_detail = str(exc)
            notice = (
                f"Gemini AI search failed ({error_detail}). "
                "Showing deterministic keyword matches instead."
            )
        except Exception as exc:
            logger.exception("Unexpected error during Gemini semantic search: %s", exc)
            error_detail = f"Unexpected AI search error: {exc}"
            notice = (
                f"Gemini AI search encountered an unexpected error ({exc}). "
                "Showing deterministic keyword matches instead."
            )
    else:
        notice = (
            "GEMINI_API_KEY is not configured on the backend; showing deterministic keyword matches. "
            "Configure GEMINI_API_KEY to enable natural-language semantic search."
            if not settings.is_gemini_configured
            else "Keyword search mode selected."
        )

    matched_hits = [
        (sc, seg) for sc, seg in scored_candidates if sc > 0.0
    ]
    matched_hits.sort(key=lambda x: x[0], reverse=True)
    hits = []
    for sc, seg in matched_hits[:30]:
        rec = seg.recording
        hits.append(
            SearchHitOut(
                recording_id=rec.id,
                recording_title=rec.title,
                workspace_mode=rec.workspace.mode,
                is_demo=rec.is_demo,
                segment_id=seg.id,
                segment_index=seg.segment_index,
                speaker_label=seg.speaker.display_label if seg.speaker else "Speaker",
                start_seconds=seg.start_seconds,
                end_seconds=seg.end_seconds,
                text=seg.text,
                relevance_reason="Matched query terms in transcript passage.",
                score=sc,
            )
        )

    return SearchResponseOut(
        query=query,
        mode_used="lexical_fallback",
        answer_summary=(
            f"Matched {len(hits)} transcript passage(s) via keyword search."
            if hits
            else "No transcript passages matched those keywords."
        ),
        notice=notice,
        error_detail=error_detail,
        hits=hits,
    )
