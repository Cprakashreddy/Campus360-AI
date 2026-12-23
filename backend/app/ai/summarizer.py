"""Local extractive complaint summarization (no external APIs or hallucinated details)."""

from dataclasses import dataclass
import re

from app.ai.preprocessing import preprocess_complaint_text

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?।])\s+|\n+")

_HIGH_SIGNAL_TERMS: frozenset[str] = frozenset(
    {
        "not",
        "no",
        "never",
        "broken",
        "damaged",
        "leaking",
        "leak",
        "tripping",
        "spark",
        "sparking",
        "smoke",
        "fire",
        "shock",
        "offline",
        "down",
        "unable",
        "urgent",
        "safety",
        "hazard",
        "ledu",
        "avvatledu",
        "ravatledu",
        "virigipoyindi",
        "లేదు",
        "రావడం",
        "పనిచేయడం",
    }
)


@dataclass(frozen=True)
class ExtractiveSummaryResult:
    summary: str
    method: str
    sentence_count_used: int


def generate_extractive_summary(
    *,
    title: str,
    description: str,
    max_chars: int = 240,
) -> ExtractiveSummaryResult:
    """Select key sentences verbatim from title + description, preserving negations and facts."""
    clean_title = " ".join((title or "").strip().split())
    clean_desc = " ".join((description or "").strip().split())
    if not clean_desc:
        return ExtractiveSummaryResult(
            summary=clean_title[:max_chars],
            method="extractive_local_nlp",
            sentence_count_used=1 if clean_title else 0,
        )

    if len(clean_desc) <= max_chars:
        if clean_title and clean_title.lower() not in clean_desc.lower():
            combined = f"{clean_title}: {clean_desc}"
            if len(combined) <= max_chars:
                return ExtractiveSummaryResult(
                    summary=combined,
                    method="extractive_local_nlp",
                    sentence_count_used=2,
                )
        return ExtractiveSummaryResult(
            summary=clean_desc,
            method="extractive_local_nlp",
            sentence_count_used=1,
        )

    raw_sentences = [
        " ".join(s.strip().split())
        for s in _SENTENCE_SPLIT_RE.split(clean_desc)
        if s.strip()
    ]
    if not raw_sentences:
        raw_sentences = [clean_desc[:max_chars]]

    scored: list[tuple[float, int, str]] = []
    for idx, sentence in enumerate(raw_sentences):
        tokens = preprocess_complaint_text(sentence).split()
        signal_hits = sum(1 for tok in tokens if tok in _HIGH_SIGNAL_TERMS)
        numeric_hits = sum(1 for tok in tokens if any(c.isdigit() for c in tok))
        lead_bonus = 1.5 if idx == 0 else 0.0
        length_score = min(len(tokens), 20) * 0.1
        score = lead_bonus + signal_hits * 2.0 + numeric_hits * 0.8 + length_score
        scored.append((score, idx, sentence))

    scored.sort(key=lambda item: (-item[0], item[1]))
    chosen_indices: list[int] = []
    running_len = len(clean_title) + 2 if clean_title else 0
    for _, idx, sent in scored:
        if idx in chosen_indices:
            continue
        projected = running_len + len(sent) + (1 if chosen_indices else 0)
        if projected <= max_chars or not chosen_indices:
            chosen_indices.append(idx)
            running_len = projected
        if len(chosen_indices) >= 2:
            break

    chosen_indices.sort()
    excerpt = " ".join(raw_sentences[i] for i in chosen_indices)
    if clean_title and clean_title.lower() not in excerpt.lower():
        final_text = f"{clean_title} — {excerpt}"
    else:
        final_text = excerpt

    if len(final_text) > max_chars:
        final_text = final_text[: max_chars - 3].rstrip() + "..."

    return ExtractiveSummaryResult(
        summary=final_text,
        method="extractive_local_nlp",
        sentence_count_used=len(chosen_indices),
    )
