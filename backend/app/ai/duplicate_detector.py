"""Local semantic duplicate detection with offline SentenceTransformer or explicit TF-IDF fallback."""

from dataclasses import dataclass
from threading import Lock
from typing import Any

import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

from app.ai.model_registry import LoadedAIArtifacts
from app.ai.preprocessing import build_multilingual_tfidf_union, combine_title_and_description
from app.core.config import Settings

_st_lock = Lock()
_st_checked = False
_st_model: Any | None = None
_st_unavailable_reason: str | None = None


@dataclass(frozen=True)
class DuplicateCandidateInput:
    complaint_id: int
    complaint_reference: str
    title: str
    description: str
    status: str
    created_at_iso: str


@dataclass(frozen=True)
class DuplicateCandidateMatch:
    complaint_id: int
    complaint_reference: str
    title: str
    status: str
    similarity_score: float
    created_at_iso: str


@dataclass(frozen=True)
class DuplicateDetectionResult:
    engine: str
    threshold_used: float
    candidates: tuple[DuplicateCandidateMatch, ...]
    note: str


def _try_load_cached_sentence_transformer(settings: Settings) -> tuple[Any | None, str | None]:
    """Load local cached multilingual SentenceTransformer without initiating network downloads."""
    global _st_checked, _st_model, _st_unavailable_reason
    if not settings.AI_ALLOW_LOCAL_EMBEDDINGS:
        return None, "Local dense embeddings disabled by configuration; using TF-IDF similarity fallback."

    with _st_lock:
        if _st_checked:
            return _st_model, _st_unavailable_reason
        _st_checked = True
        try:
            from sentence_transformers import SentenceTransformer  # type: ignore

            # Strictly local_files_only=True so complaint submission never triggers unexpected weight downloads.
            model = SentenceTransformer(
                settings.AI_EMBEDDING_MODEL_NAME,
                device="cpu",
                local_files_only=True,
            )
            _st_model = model
            _st_unavailable_reason = None
            return _st_model, None
        except Exception:
            _st_model = None
            _st_unavailable_reason = (
                "Multilingual SentenceTransformer cache unavailable locally; "
                "using explicitly labeled TF-IDF cosine similarity fallback."
            )
            return None, _st_unavailable_reason


def detect_semantic_duplicates(
    *,
    target_title: str,
    target_description: str,
    eligible_pool: list[DuplicateCandidateInput],
    artifacts: LoadedAIArtifacts,
    settings: Settings,
) -> DuplicateDetectionResult:
    """Rank same-facility, unresolved, non-sensitive candidate duplicates by cosine similarity."""
    if not eligible_pool:
        return DuplicateDetectionResult(
            engine="none_needed",
            threshold_used=settings.AI_DUPLICATE_SIMILARITY_THRESHOLD,
            candidates=(),
            note="No other unresolved complaints exist at this registered facility.",
        )

    target_text = combine_title_and_description(target_title, target_description)
    pool_texts = [
        combine_title_and_description(item.title, item.description)
        for item in eligible_pool
    ]

    st_model, st_note = _try_load_cached_sentence_transformer(settings)
    if st_model is not None:
        embeddings = st_model.encode(
            [target_text, *pool_texts],
            normalize_embeddings=True,
            convert_to_numpy=True,
        )
        sims = np.dot(embeddings[1:], embeddings[0])
        threshold = settings.AI_DUPLICATE_SIMILARITY_THRESHOLD
        engine = "sentence_transformers"
        note = (
            f"Semantic similarity via cached {settings.AI_EMBEDDING_MODEL_NAME} "
            f"(normalized cosine score; not a probability)."
        )
    else:
        vectorizer = artifacts.duplicate_vectorizer
        if vectorizer is not None and artifacts.duplicate_tfidf_ready:
            matrix = vectorizer.transform([target_text, *pool_texts])
            sims = cosine_similarity(matrix[0:1], matrix[1:])[0]
            engine = "tfidf_fallback"
            threshold = settings.AI_FALLBACK_DUPLICATE_THRESHOLD
            note = (
                f"{st_note or 'Using trained TF-IDF fallback.'} "
                f"Cosine similarity threshold={threshold:.2f} (not a probability; fallback quality may differ from dense embeddings)."
            )
        else:
            # On-the-fly vocabulary fallback across the facility's eligible pool if artifact is absent
            adhoc_vec = build_multilingual_tfidf_union(
                min_df_word=1, min_df_char=1, word_max_features=4000, char_max_features=6000
            )
            matrix = adhoc_vec.fit_transform([target_text, *pool_texts])
            sims = cosine_similarity(matrix[0:1], matrix[1:])[0]
            engine = "tfidf_adhoc_fallback"
            threshold = settings.AI_FALLBACK_DUPLICATE_THRESHOLD
            note = (
                "Both SentenceTransformer weights and saved TF-IDF vectorizer unavailable; "
                "used facility-local TF-IDF cosine fallback (similarity is not a probability)."
            )

    scored: list[DuplicateCandidateMatch] = []
    for item, raw_score in zip(eligible_pool, sims):
        score = max(0.0, min(1.0, float(raw_score)))
        if score >= threshold:
            scored.append(
                DuplicateCandidateMatch(
                    complaint_id=item.complaint_id,
                    complaint_reference=item.complaint_reference,
                    title=item.title,
                    status=item.status,
                    similarity_score=round(score, 4),
                    created_at_iso=item.created_at_iso,
                )
            )

    scored.sort(key=lambda m: m.similarity_score, reverse=True)
    top_candidates = tuple(scored[: settings.AI_MAX_DUPLICATE_CANDIDATES])
    return DuplicateDetectionResult(
        engine=engine,
        threshold_used=threshold,
        candidates=top_candidates,
        note=note,
    )
