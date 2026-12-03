"""Rule-guarded VADER sentiment classification."""

import re

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

from intelligence.text_utils import is_mostly_devanagari, normalize

# Load VADER once at module level to keep per-call latency low.
_ANALYZER = SentimentIntensityAnalyzer()

POSITIVE_THRESHOLD = 0.35
NEGATIVE_THRESHOLD = -0.35
MIN_WORDS = 3

_HINGLISH_WORDS: tuple[str, ...] = (
    "nahi",
    "hai",
    "bahut",
    "kya",
    "accha",
    "acha",
    "kaam",
    "raha",
    "rahi",
    "bekar",
    "badhiya",
)
_HINGLISH_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (word, re.compile(rf"\b{re.escape(word)}\b")) for word in _HINGLISH_WORDS
]

_SARCASM_MARKERS: tuple[str, ...] = (
    "yeah right",
    "great, another",
    "thanks for nothing",
    "oh wonderful",
    "just great",
)


def get_sentiment(text: str | None) -> tuple[str, str]:
    """Return (sentiment, reason) using guard rules and VADER compound score."""
    normalized = normalize(text)
    if not normalized:
        return ("uncertain", "empty or missing text")

    if len(normalized.split()) < MIN_WORDS:
        return ("uncertain", f"fewer than {MIN_WORDS} words")

    if is_mostly_devanagari(text):
        return ("uncertain", "mostly Devanagari text")

    for word, pattern in _HINGLISH_PATTERNS:
        if pattern.search(normalized):
            return ("uncertain", f"Hinglish word detected: '{word}'")

    for marker in _SARCASM_MARKERS:
        if marker in normalized:
            return ("uncertain", f"sarcasm marker detected: '{marker}'")

    compound = _ANALYZER.polarity_scores(text.strip())["compound"]
    if compound >= POSITIVE_THRESHOLD:
        return ("positive", f"VADER compound={compound:.3f} (>= {POSITIVE_THRESHOLD})")
    if compound <= NEGATIVE_THRESHOLD:
        return ("negative", f"VADER compound={compound:.3f} (<= {NEGATIVE_THRESHOLD})")
    return (
        "neutral",
        f"VADER compound={compound:.3f} (between {NEGATIVE_THRESHOLD} and {POSITIVE_THRESHOLD})",
    )
