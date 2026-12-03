"""Dummy feedback analyzer implementing the Task B1 contract."""

from typing import Any

# Three distinct valid combinations rotated by len(text) % 3.
_DUMMY_COMBINATIONS: tuple[dict[str, Any], ...] = (
    {
        "category": "bug",
        "sentiment": "negative",
        "confidence": 0.85,
        "theme": "uncertain",
    },
    {
        "category": "feature_request",
        "sentiment": "neutral",
        "confidence": 0.72,
        "theme": "uncertain",
    },
    {
        "category": "praise",
        "sentiment": "positive",
        "confidence": 0.91,
        "theme": "uncertain",
    },
)

_CONTRACT_KEYS: tuple[str, ...] = ("category", "sentiment", "confidence", "theme")


def analyze_explained(text: str | None) -> dict[str, Any]:
    """Return dummy category, sentiment, confidence, theme, and explanation."""
    if not isinstance(text, str) or not text.strip():
        return {
            "category": "uncertain",
            "sentiment": "uncertain",
            "confidence": 0.0,
            "theme": "uncertain",
            "explanation": {"note": "dummy output"},
        }

    selected = _DUMMY_COMBINATIONS[len(text) % 3]
    return {
        "category": selected["category"],
        "sentiment": selected["sentiment"],
        "confidence": selected["confidence"],
        "theme": selected["theme"],
        "explanation": {"note": "dummy output"},
    }


def analyze(text: str | None) -> dict[str, Any]:
    """Return only the four contract keys from analyze_explained."""
    explained = analyze_explained(text)
    return {key: explained[key] for key in _CONTRACT_KEYS}
