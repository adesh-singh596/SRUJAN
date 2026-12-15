"""Taxonomy-based feedback theme matching."""

import json
from pathlib import Path
import re

from intelligence.text_utils import normalize

_TAXONOMY_PATH = Path(__file__).resolve().parent.parent / "sample_data" / "taxonomy.json"
_DEFAULT_FALLBACK = "uncertain"

# Each keyword entry is (keyword, compiled_regex_or_None, word_count).
# Devanagari keywords use None and match as plain substrings.
_KeywordEntry = tuple[str, re.Pattern[str] | None, int]
_ThemePatterns = list[tuple[str, list[_KeywordEntry]]]


def _has_devanagari(text: str) -> bool:
    """Return True if text contains any Devanagari character."""
    return any("\u0900" <= ch <= "\u097f" for ch in text)


def _is_word_char(ch: str) -> bool:
    """Return True if a single character is matched by regex \\w."""
    return ch.isalnum() or ch == "_"


# Endings that a one-word Latin keyword may carry: crash -> crashes, crashed, crashing; delay -> delayed.
# Only for keywords of 4+ letters, so short words such as "tip" or "upi" stay exact.
_WORD_ENDINGS = r"(?:s|es|d|ed|ing)?"


def _compile_latin_keyword(keyword: str) -> re.Pattern[str]:
    """Compile a whole-word/phrase boundary regex for a Latin-script keyword."""
    left = r"(?<!\w)" if _is_word_char(keyword[0]) else ""
    right = r"(?!\w)" if _is_word_char(keyword[-1]) else ""
    body = re.escape(keyword)
    if " " not in keyword and keyword.isalpha() and len(keyword) >= 4:
        body += _WORD_ENDINGS
    return re.compile(f"{left}{body}{right}")


def _build_keyword_entry(raw_keyword: str) -> _KeywordEntry | None:
    """Normalize a keyword and pre-compile its matcher with its word count."""
    norm_kw = normalize(raw_keyword)
    if not norm_kw:
        return None
    word_count = len(norm_kw.split())
    if _has_devanagari(norm_kw):
        return (norm_kw, None, word_count)
    return (norm_kw, _compile_latin_keyword(norm_kw), word_count)


def _load_taxonomy(
    path: Path,
) -> tuple[_ThemePatterns, dict[str, str | None], str]:
    """Load taxonomy JSON from path and pre-compile matchers once at import."""
    try:
        raw_text = path.read_text(encoding="utf-8")
        data = json.loads(raw_text)
        if not isinstance(data, dict) or not isinstance(data.get("themes"), list):
            raise ValueError("expected JSON object with a 'themes' list")

        raw_fallback = data.get("fallback", _DEFAULT_FALLBACK)
        fallback = (
            raw_fallback.strip()
            if isinstance(raw_fallback, str) and raw_fallback.strip()
            else _DEFAULT_FALLBACK
        )

        loaded: _ThemePatterns = []
        product_areas: dict[str, str | None] = {}
        for entry in data["themes"]:
            if not isinstance(entry, dict):
                raise ValueError("each theme entry must be an object")

            # Support both the real "id" key and the legacy "name" key.
            raw_id = entry.get("id")
            raw_name = entry.get("name")
            if isinstance(raw_id, str) and raw_id.strip():
                theme_id = raw_id.strip()
            elif isinstance(raw_name, str) and raw_name.strip():
                theme_id = raw_name.strip()
            else:
                raise ValueError("each theme must have a non-empty string 'id' or 'name'")

            keywords = entry.get("keywords")
            if not isinstance(keywords, list):
                raise ValueError(f"theme '{theme_id}' must have a 'keywords' list")

            compiled_keywords: list[_KeywordEntry] = []
            for kw in keywords:
                if isinstance(kw, str):
                    built = _build_keyword_entry(kw)
                    if built is not None:
                        compiled_keywords.append(built)

            raw_area = entry.get("product_area")
            product_areas[theme_id] = (
                raw_area.strip() if isinstance(raw_area, str) and raw_area.strip() else None
            )
            loaded.append((theme_id, compiled_keywords))

        if not loaded:
            raise ValueError("taxonomy contains no themes")
        return loaded, product_areas, fallback
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(
            f"Warning: could not load taxonomy from {path} ({exc}). "
            "All themes will be 'uncertain'."
        )
        return [], {}, _DEFAULT_FALLBACK


# Load taxonomy once at module import time.
_THEME_PATTERNS, _PRODUCT_AREAS, _FALLBACK = _load_taxonomy(_TAXONOMY_PATH)


def _load_tie_order(path: Path) -> list[str]:
    """Optional "tie_order" list in the taxonomy. Without it, a tie stays "uncertain" (the old rule)."""
    try:
        order = json.loads(path.read_text(encoding="utf-8")).get("tie_order", [])
        return [t for t in order if isinstance(t, str)]
    except (OSError, json.JSONDecodeError, AttributeError):
        return []


_TIE_ORDER = _load_tie_order(_TAXONOMY_PATH)


def get_product_area(theme_id: str | None) -> str | None:
    """Return the product_area for a loaded theme id, or None if unavailable."""
    if not isinstance(theme_id, str):
        return None
    return _PRODUCT_AREAS.get(theme_id.strip())


def get_theme(text: str | None) -> tuple[str, list[str]]:
    """Return (theme_id, matched_keywords) following taxonomy match_rule."""
    normalized = normalize(text)
    if not normalized or not _THEME_PATTERNS:
        return ("uncertain", [])

    scored: list[tuple[int, str, list[str]]] = []
    for theme_id, keyword_entries in _THEME_PATTERNS:
        matched: list[str] = []
        score = 0
        for kw, pattern, word_count in keyword_entries:
            is_match = (kw in normalized) if pattern is None else bool(pattern.search(normalized))
            if is_match:
                matched.append(kw)
                score += word_count
        scored.append((score, theme_id, matched))

    scored.sort(key=lambda item: item[0], reverse=True)
    top_score, top_theme, top_matches = scored[0]

    if top_score == 0:
        return (_FALLBACK, [])

    if len(scored) > 1 and scored[1][0] == top_score:
        tied = [item for item in scored if item[0] == top_score]
        ranked = [item for item in tied if item[1] in _TIE_ORDER]
        if not ranked:
            return ("uncertain", [])
        ranked.sort(key=lambda item: _TIE_ORDER.index(item[1]))
        return (ranked[0][1], ranked[0][2])

    return (top_theme, top_matches)
