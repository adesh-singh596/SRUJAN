"""Group key helper for near-duplicate template feedback sentences."""

import re
import unicodedata

# Leading greetings to strip (longer phrases first so "hello team" matches before "hello").
_LEADING_GREETING_RE = re.compile(
    r"^\s*(?:hello\s+team|dear\s+team|hello|hi|fyi)(?:[\s,:;\-!]+|$)"
)

# Trailing boilerplate phrases (including "this happened ..." and "second time this ...").
_TRAILING_BOILERPLATE_RE = re.compile(
    r"[\s,;:\-–—.]*"
    r"(?:please\s+look\s+into\s+this|please\s+check|kindly\s+look(?:\s+into\s+this)?|"
    r"this\s+happened\b.*|second\s+time\s+this\b.*)"
    r"[.!?…\s]*$"
)

# Emoji joiners and variation selectors that do not have category 'S' or 'P'.
_EMOJI_MODIFIERS = {"\u200d", "\ufe0e", "\ufe0f"}


def _strip_emoji_and_punctuation(text: str) -> str:
    """Replace punctuation, symbols/emoji, and emoji modifiers with spaces."""
    chars: list[str] = []
    for ch in text:
        if ch in _EMOJI_MODIFIERS:
            chars.append(" ")
            continue
        category = unicodedata.category(ch)
        if category.startswith(("P", "S")):
            chars.append(" ")
        else:
            chars.append(ch)
    return "".join(chars)


def core_text(text: str | None) -> str:
    """Return a normalized group key for near-duplicate template sentences.

    Steps:
    1. Lowercase and trim whitespace.
    2. Strip leading greetings ("hi", "hello team", "hello", "fyi:", "dear team").
    3. Strip trailing boilerplate ("please look into this", "please check",
       "this happened ...", "second time this ...", "kindly look").
    4. Remove emoji and punctuation.
    5. Collapse whitespace to single spaces.
    """
    if not isinstance(text, str):
        return ""

    cleaned = text.strip().lower()

    # Strip repeated leading greetings if any (e.g., "FYI: Hi, ...").
    while True:
        updated = _LEADING_GREETING_RE.sub("", cleaned, count=1).strip()
        if updated == cleaned:
            break
        cleaned = updated

    # Strip trailing boilerplate.
    cleaned = _TRAILING_BOILERPLATE_RE.sub("", cleaned).strip()

    # Remove emoji and punctuation, then collapse whitespace.
    cleaned = _strip_emoji_and_punctuation(cleaned)
    return " ".join(cleaned.split())
