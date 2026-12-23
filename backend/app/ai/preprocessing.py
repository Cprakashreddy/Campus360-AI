"""Multilingual text preprocessing for English, Telugu script, and Romanized Telugu.

Designed for local Scikit-learn TF-IDF word + character n-gram pipelines:
- Normalizes Unicode (NFKC) and whitespace while preserving Telugu script (U+0C00..U+0C7F)
- Retains negation cues ('not', 'no', 'never', 'ledu', 'avvatledu', 'లేదు') and safety terms
- Uses Telugu-mark-safe tokenization so combining vowel signs remain intact
- Safe for Joblib serialization (all callables live in an importable app module)
"""

import re
import unicodedata

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import FeatureUnion

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_CTRL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b\u200c\u200d\ufeff]+")
_MULTI_SPACE_RE = re.compile(r"\s+")
_REPEAT_PUNCT_RE = re.compile(r"([!?.,])\1+")

# Tokenizes English words, alphanumeric codes, AND Telugu syllabic tokens cleanly
# without splitting at Unicode combining vowel signs/virama (Mc/Mn).
WORD_TOKEN_PATTERN = r"[^\s.,!?;:\"'()\[\]{}<>/\\|@#$%^&*+=~`]{2,}"

_CONTRACTIONS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bdoesn['’]t\b"), "does not"),
    (re.compile(r"\bdon['’]t\b"), "do not"),
    (re.compile(r"\bdidn['’]t\b"), "did not"),
    (re.compile(r"\bisn['’]t\b"), "is not"),
    (re.compile(r"\baren['’]t\b"), "are not"),
    (re.compile(r"\bwasn['’]t\b"), "was not"),
    (re.compile(r"\bweren['’]t\b"), "were not"),
    (re.compile(r"\bcan['’]t\b"), "cannot"),
    (re.compile(r"\bwon['’]t\b"), "will not"),
    (re.compile(r"\bhaven['’]t\b"), "have not"),
    (re.compile(r"\bhasn['’]t\b"), "has not"),
    (re.compile(r"\bit['’]s\b"), "it is"),
    (re.compile(r"\bthere['’]s\b"), "there is"),
)


def _ascii_lowercase_preserving_telugu(text: str) -> str:
    return "".join(ch.lower() if "A" <= ch <= "Z" else ch for ch in text)


def preprocess_complaint_text(text: object) -> str:
    """Safely normalize English, Telugu Unicode, and Romanized Telugu complaint text."""
    if text is None:
        return ""
    normalized = unicodedata.normalize("NFKC", str(text))
    cleaned = _CTRL_CHARS_RE.sub("", normalized)
    cleaned = _HTML_TAG_RE.sub(" ", cleaned)
    cleaned = _ascii_lowercase_preserving_telugu(cleaned)
    for pattern, repl in _CONTRACTIONS:
        cleaned = pattern.sub(repl, cleaned)
    cleaned = _REPEAT_PUNCT_RE.sub(r"\1", cleaned)
    cleaned = _MULTI_SPACE_RE.sub(" ", cleaned).strip()
    return cleaned


def combine_title_and_description(title: str, description: str) -> str:
    """Join title and description cleanly without injecting student or future data."""
    t = (title or "").strip()
    d = (description or "").strip()
    if t and d:
        return f"{t}. {d}"
    return t or d


def build_multilingual_tfidf_union(
    *,
    word_max_features: int = 12000,
    char_max_features: int = 18000,
    min_df_word: int = 2,
    min_df_char: int = 3,
) -> FeatureUnion:
    """Construct combined word + char_wb TF-IDF feature extractor for multilingual robustness."""
    word_vec = TfidfVectorizer(
        preprocessor=preprocess_complaint_text,
        analyzer="word",
        token_pattern=WORD_TOKEN_PATTERN,
        ngram_range=(1, 2),
        sublinear_tf=True,
        min_df=min_df_word,
        max_features=word_max_features,
    )
    char_vec = TfidfVectorizer(
        preprocessor=preprocess_complaint_text,
        analyzer="char_wb",
        ngram_range=(3, 5),
        sublinear_tf=True,
        min_df=min_df_char,
        max_features=char_max_features,
    )
    return FeatureUnion([("word", word_vec), ("char", char_vec)])
