"""Rule-guarded VADER sentiment classification."""

import re

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

from intelligence.text_utils import is_mostly_devanagari, normalize

# Load VADER once at module level and extend its lexicon with domain terms.
_ANALYZER = SentimentIntensityAnalyzer()

_DOMAIN_LEXICON: dict[str, float] = {
    # Negative food-delivery and app-reliability terms
    "cold": -1.8,
    "stale": -2.2,
    "soggy": -2.0,
    "leaking": -2.0,
    "leak": -1.8,
    "spilled": -2.0,
    "damaged": -2.2,
    "missing": -2.0,
    "wrong": -2.2,
    "late": -1.8,
    "delayed": -2.0,
    "delay": -1.8,
    "slow": -1.8,
    "stuck": -1.8,
    "hang": -2.0,
    "hangs": -2.0,
    "hanging": -2.0,
    "freeze": -2.0,
    "freezes": -2.0,
    "freezing": -2.0,
    "crash": -2.2,
    "crashes": -2.2,
    "crashed": -2.2,
    "crashing": -2.2,
    "rude": -2.4,
    "overcharged": -2.5,
    "declined": -2.0,
    "decline": -1.8,
    "unusable": -2.6,
    "unhelpful": -2.0,
    "disappears": -1.8,
    "confusing": -1.6,
    "smaller": -1.5,
    "worst": -3.0,
    "horrible": -2.6,
    "poor": -2.2,
    "never": -1.5,
    "bug": -1.8,
    "bugs": -1.8,
    # Positive food-delivery terms
    "fresh": 2.0,
    "tasty": 2.2,
    "delicious": 2.5,
    "quick": 1.8,
    "prompt": 1.8,
    "hot": 1.5,
    "polite": 2.0,
    "smooth": 1.8,
    "smoothly": 2.0,
    "fast": 1.6,
    # Neutralize politeness, greeting, and filler words that inflate VADER scores
    "please": 0.0,
    "kindly": 0.0,
    "hello": 0.0,
    "hi": 0.0,
    "fyi": 0.0,
    "team": 0.0,
    "help": 0.0,
    "look": 0.0,
    "support": 0.0,
    "save": 0.0,
}
_ANALYZER.lexicon.update(_DOMAIN_LEXICON)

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

# Multi-word or structural negative phrases that VADER cannot score word by word.
_NEGATIVE_PHRASES: tuple[str, ...] = (
    "logging me out",
    "logged out",
    "keeps logging",
    "resets",
    "not working",
    "never arrived",
    "not arrived",
    "not delivered",
    "not received",
    "still waiting",
    "waiting for",
    "wrong order",
    "wrong item",
    "charged twice",
    "no response",
    "no reply",
    "not able to",
    "unable to",
    "did not help",
    "didn't help",
    "takes forever",
    "take forever",
    "not applying",
    "won't open",
    "blank screen",
    "force close",
    "not accurate",
    "never accurate",
    "no update",
    "no updates",
)
_NEGATIVE_PHRASE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (phrase, re.compile(rf"\b{re.escape(phrase)}\b")) for phrase in _NEGATIVE_PHRASES
]


def _find_negative_phrase(normalized_text: str) -> str | None:
    """Return the first matching negative phrase in normalized_text, or None."""
    for phrase, pattern in _NEGATIVE_PHRASE_PATTERNS:
        if pattern.search(normalized_text):
            return phrase
    return None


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

    matched_phrase = _find_negative_phrase(normalized)
    if matched_phrase is not None and compound < POSITIVE_THRESHOLD:
        return (
            "negative",
            f"negative phrase detected: '{matched_phrase}' (VADER compound={compound:.3f})",
        )

    if compound >= POSITIVE_THRESHOLD:
        return ("positive", f"VADER compound={compound:.3f} (>= {POSITIVE_THRESHOLD})")
    if compound <= NEGATIVE_THRESHOLD:
        return ("negative", f"VADER compound={compound:.3f} (<= {NEGATIVE_THRESHOLD})")
    return (
        "neutral",
        f"VADER compound={compound:.3f} (between {NEGATIVE_THRESHOLD} and {POSITIVE_THRESHOLD})",
    )
