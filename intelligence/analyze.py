"""Feedback analyzer combining category rules, VADER sentiment, and taxonomy themes."""

from typing import Any

from intelligence.category_rules import classify_category
from intelligence.sentiment import get_sentiment
from intelligence.themes import get_theme

_CONTRACT_KEYS: tuple[str, ...] = ("category", "sentiment", "confidence", "theme")


def analyze_explained(text: str | None) -> dict[str, Any]:
    """Return category, sentiment, confidence, theme, and explanation details."""
    if not isinstance(text, str) or not text.strip():
        _, sentiment_reason = get_sentiment(text)
        return {
            "category": "uncertain",
            "sentiment": "uncertain",
            "confidence": 0.0,
            "theme": "uncertain",
            "explanation": {
                "category_rule": [],
                "sentiment_reason": sentiment_reason,
                "theme_keywords": [],
            },
        }

    category, confidence, matched_keywords = classify_category(text)
    sentiment, sentiment_reason = get_sentiment(text)
    theme, theme_keywords = get_theme(text)

    return {
        "category": category,
        "sentiment": sentiment,
        "confidence": confidence,
        "theme": theme,
        "explanation": {
            "category_rule": matched_keywords,
            "sentiment_reason": sentiment_reason,
            "theme_keywords": theme_keywords,
        },
    }


def analyze(text: str | None) -> dict[str, Any]:
    """Return only the four contract keys from analyze_explained."""
    explained = analyze_explained(text)
    return {key: explained[key] for key in _CONTRACT_KEYS}
