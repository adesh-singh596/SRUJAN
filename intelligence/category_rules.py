"""Rule-based feedback category classification."""

import re

from intelligence.text_utils import is_mostly_devanagari, normalize

CONFIDENCE_THRESHOLD = 0.4

CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "bug": (
        # English
        "bug",
        "crash",
        "error",
        "fail",
        "freeze",
        "hang",
        "stuck",
        "glitch",
        "reset",
        "disappear",
        "blank screen",
        "force close",
        "not working",
        "not loading",
        "not applying",
        "won't open",
        "logged out",
        "logging out",
        "logging me out",
        "keeps logging",
        # Hinglish
        "hang karta",
        "band ho jata",
        "chal nahi raha",
        "kaam nahi kar raha",
        "nahi ho raha",
        "paise kat gaye",
        # Devanagari
        "क्रैश",
        "हैंग",
        "काम नहीं",
        "बंद हो जाता",
        "फेल हो गया",
        "पैसे कट गए",
        "नहीं हो रहा",
    ),
    "feature_request": (
        # English
        "please add",
        "option to",
        "dark mode",
        "can we have",
        "want to be able",
        "support for",
        "wish there was",
        "would be great if",
        "need a feature",
        "would love",
        "please let us",
        "please show",
        "allow us to",
        # Hinglish
        "chahiye",
        "add karo",
        "add kar do",
        # Devanagari
        "चाहिए",
        "जोड़ें",
        "विकल्प",
    ),
    "complaint": (
        # English - food quality & order accuracy
        "cold",
        "stale",
        "leak",
        "spilled",
        "damaged",
        "soggy",
        "spoiled",
        "wrong order",
        "wrong item",
        "missing",
        "smaller than",
        "small portion",
        # English - delivery, support, payment & refund
        "late",
        "delay",
        "rude",
        "never arrived",
        "not arrived",
        "not delivered",
        "not received",
        "inaccurate",
        "no update",
        "overcharged",
        "charged twice",
        "extra charge",
        "decline",
        "refund delay",
        "no refund",
        "still waiting",
        "waiting for",
        "takes forever",
        "take forever",
        "did not help",
        "didn't help",
        "unhelpful",
        "no reply",
        "no response",
        "confusing",
        # English - general dissatisfaction
        "disappointed",
        "terrible",
        "unacceptable",
        "worst",
        "poor",
        "horrible",
        "slow",
        "waited",
        # Hinglish
        "kharab",
        "ganda",
        "thanda",
        "galat",
        "der se",
        "nahi mila",
        "nahi aaya",
        "bahut slow",
        "bekar",
        "jawab nahi",
        "jawab hi nahi",
        "bahut time",
        # Devanagari
        "खराब",
        "गलत",
        "देर",
        "ठंडा",
        "नहीं मिला",
        "नहीं आया",
        "धीमा",
        "जवाब नहीं",
        "उशिरा",
    ),
    "suggestion": (
        # English
        "suggest",
        "should",
        "maybe",
        "idea",
        "would help",
        "better if",
        "consider",
        "it would be nice",
        "recommend",
        # Hinglish
        "sujhav",
        "behtar ho sakta",
        "improve karo",
        # Devanagari
        "सुझाव",
        "बेहतर होगा",
        "सुधार",
    ),
    "praise": (
        # English
        "tasty",
        "fresh",
        "delicious",
        "amazing",
        "excellent",
        "love",
        "great service",
        "great food",
        "great app",
        "thank",
        "on time",
        "quick",
        "super",
        "polite",
        "helpful",
        "smooth",
        "awesome",
        "wonderful",
        "very happy",
        "happy with",
        "keep it up",
        "fast delivery",
        # Hinglish
        "accha",
        "acha",
        "mast",
        "zabardast",
        "badhiya",
        "garam",
        "shandar",
        # Devanagari
        "बढ़िया",
        "शानदार",
        "स्वादिष्ट",
        "अच्छा",
        "ताजा",
        "चांगला",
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


def _has_devanagari(text: str) -> bool:
    """Return True if text contains any Devanagari character."""
    return any("\u0900" <= ch <= "\u097f" for ch in text)


def _compile_patterns() -> dict[str, list[tuple[str, re.Pattern[str] | None]]]:
    """Compile stem-matching regexes for Latin keywords once at import time."""
    compiled: dict[str, list[tuple[str, re.Pattern[str] | None]]] = {}
    for category, keywords in CATEGORY_KEYWORDS.items():
        entries: list[tuple[str, re.Pattern[str] | None]] = []
        for kw in keywords:
            # Devanagari word boundaries are unreliable, and "?" is punctuation;
            # match both as plain substrings (pattern=None).
            if kw == "?" or _has_devanagari(kw):
                entries.append((kw, None))
            else:
                # Match at a word start and allow common suffixes (e.g. crash/crashes/crashing).
                pattern = re.compile(rf"\b{re.escape(kw)}\w*")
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
