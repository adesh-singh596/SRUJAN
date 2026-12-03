"""Taxonomy-based feedback theme matching."""

import json
from pathlib import Path
import re

from intelligence.text_utils import normalize

_TAXONOMY_PATH = Path(__file__).resolve().parent.parent / "sample_data" / "taxonomy.json"

# Each entry is (theme_name, [(keyword, compiled_regex), ...]).
_ThemePatterns = list[tuple[str, list[tuple[str, re.Pattern[str]]]]]


def _compile_keyword(keyword: str) -> re.Pattern[str]:
    """Compile a whole-word/phrase case-insensitive boundary regex."""
    return re.compile(rf"(?<!\w){re.escape(keyword)}(?!\w)")


def _load_taxonomy(path: Path) -> _ThemePatterns:
    """Load taxonomy JSON from path and pre-compile keyword regexes."""
    try:
        raw_text = path.read_text(encoding="utf-8")
        data = json.loads(raw_text)
        if not isinstance(data, dict) or not isinstance(data.get("themes"), list):
            raise ValueError("expected JSON object with a 'themes' list")

        loaded: _ThemePatterns = []
        for entry in data["themes"]:
            if not isinstance(entry, dict):
                raise ValueError("each theme entry must be an object")
            name = entry.get("name")
            keywords = entry.get("keywords")
            if not isinstance(name, str) or not name.strip():
                raise ValueError("each theme must have a non-empty string 'name'")
            if not isinstance(keywords, list):
                raise ValueError(f"theme '{name}' must have a 'keywords' list")

            compiled_keywords: list[tuple[str, re.Pattern[str]]] = []
            for kw in keywords:
                norm_kw = normalize(kw) if isinstance(kw, str) else ""
                if norm_kw:
                    compiled_keywords.append((norm_kw, _compile_keyword(norm_kw)))
            loaded.append((name.strip(), compiled_keywords))

        if not loaded:
            raise ValueError("taxonomy contains no themes")
        return loaded
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(
            f"Warning: could not load taxonomy from {path} ({exc}). "
            "All themes will be 'uncertain'."
        )
        return []


# Load taxonomy once at module import time.
_THEME_PATTERNS: _ThemePatterns = _load_taxonomy(_TAXONOMY_PATH)


def get_theme(text: str | None) -> tuple[str, list[str]]:
    """Return (theme, matched_keywords) using whole-word/phrase matching."""
    normalized = normalize(text)
    if not normalized or not _THEME_PATTERNS:
        return ("uncertain", [])

    scored: list[tuple[int, str, list[str]]] = []
    for theme_name, keyword_patterns in _THEME_PATTERNS:
        matched = [
            kw for kw, pattern in keyword_patterns if pattern.search(normalized)
        ]
        scored.append((len(matched), theme_name, matched))

    scored.sort(key=lambda item: item[0], reverse=True)
    top_score, top_theme, top_matches = scored[0]

    if top_score == 0:
        return ("uncertain", [])

    if len(scored) > 1 and scored[1][0] == top_score:
        return ("uncertain", [])

    return (top_theme, top_matches)
