"""Rule-based feedback category classification."""

import re

from intelligence.text_utils import is_mostly_devanagari, normalize

CONFIDENCE_THRESHOLD = 0.4

CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "bug": (
        "crash",
        "crashes",
        "error",
        "errors",
        "not working",
        "bug",
        "freezes",
        "fails",
        "kaam nahi kar raha",
        "band ho jata",
    ),
    "feature_request": (
        "please add",
        "would be great if",
        "need a feature",
        "support for",
        "feature chahiye",
        "add karo",
    ),
    "complaint": (
        "disappointed",
        "terrible",
        "unacceptable",
        "slow",
        "waited",
        "bahut slow",
        "bekar",
    ),
    "suggestion": (
        "suggest",
        "you should",
        "it would help",
        "consider",
        "behtar ho sakta",
        "improve karo",
    ),
    "praise": (
        "love",
        "great service",
        "excellent",
        "thank you",
        "happy with",
        "bahut accha",
        "bahut badhiya",
    ),
    "question": (
        "?",
        "how do i",
        "how can i",
        "is it possible",
        "when will",
        "kaise kare",
        "kab tak",
    ),
}


def _compile_patterns() -> dict[str, list[tuple[str, re.Pattern[str] | None]]]:
    """Compile word-boundary regexes once at import time for fast matching."""
    compiled: dict[str, list[tuple[str, re.Pattern[str] | None]]] = {}
    for category, keywords in CATEGORY_KEYWORDS.items():
        entries: list[tuple[str, re.Pattern[str] | None]] = []
        for kw in keywords:
            if kw == "?":
                entries.append((kw, None))
            else:
                pattern = re.compile(rf"\b{re.escape(kw)}\b")
                entries.append((kw, pattern))
        compiled[category] = entries
    return compiled


_COMPILED_PATTERNS = _compile_patterns()


def _find_matches(normalized_text: str) -> dict[str, list[str]]:
    """Return matched keywords for each category."""
    matches: dict[str, list[str]] = {}
    for category, entries in _COMPILED_PATTERNS.items():
        found: list[str] = []
        for kw, pattern in entries:
            if pattern is None:
                if kw in normalized_text:
                    found.append(kw)
            elif pattern.search(normalized_text):
                found.append(kw)
        matches[category] = found
    return matches


def _compute_confidence(winning_score: int, runner_up_score: int) -> float:
    """Compute confidence in [0, 1] from winning score and margin over runner-up.

    Formula:
    - If winning_score == 0, confidence is 0.0.
    - Otherwise, combine two parts:
      1) score_strength = min(winning_score / 3.0, 1.0)
         (rewards multiple matching keywords, saturating at 3 matches)
      2) margin_ratio = (winning_score - runner_up_score) / winning_score
         (1.0 when uncontested, 0.0 on a tie)
    - confidence = 0.35 * score_strength + 0.65 * margin_ratio
      An uncontested single match gives ~0.77 (above CONFIDENCE_THRESHOLD=0.4),
      while any tie has margin_ratio=0.0 and stays at <=0.35 (below threshold).
    """
    if winning_score <= 0:
        return 0.0

    margin = winning_score - runner_up_score
    score_strength = min(winning_score / 3.0, 1.0)
    margin_ratio = margin / winning_score
    return round(0.35 * score_strength + 0.65 * margin_ratio, 2)


def classify_category(text: str | None) -> tuple[str, float, list[str]]:
    """Classify feedback text into (category, confidence, matched_keywords)."""
    normalized = normalize(text)
    if not normalized:
        return ("uncertain", 0.0, [])

    matches_by_category = _find_matches(normalized)
    scored = sorted(
        ((len(kws), cat, kws) for cat, kws in matches_by_category.items()),
        key=lambda item: item[0],
        reverse=True,
    )

    winning_score, winning_category, winning_keywords = scored[0]
    runner_up_score = scored[1][0] if len(scored) > 1 else 0

    if winning_score == 0:
        return ("uncertain", 0.0, [])

    confidence = _compute_confidence(winning_score, runner_up_score)

    # Cap confidence at 0.5 for mostly-Devanagari text unless a keyword clearly matched.
    if is_mostly_devanagari(text) and not winning_keywords:
        confidence = min(confidence, 0.5)

    if confidence < CONFIDENCE_THRESHOLD:
        tied_keywords: list[str] = []
        for score, _, kws in scored:
            if score == winning_score:
                for kw in kws:
                    if kw not in tied_keywords:
                        tied_keywords.append(kw)
        return ("uncertain", confidence, tied_keywords)

    return (winning_category, confidence, winning_keywords)
