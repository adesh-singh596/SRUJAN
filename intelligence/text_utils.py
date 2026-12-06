"""Text normalization and script-detection helpers."""

_DEVANAGARI_START = "\u0900"
_DEVANAGARI_END = "\u097f"


def normalize(text: str | None) -> str:
    """Return lowercased and stripped text, or empty string for None/non-text."""
    if not isinstance(text, str):
        return ""
    return text.strip().lower()


def is_mostly_devanagari(text: str | None) -> bool:
    """Return True if more than 50% of letters in text are Devanagari."""
    if not isinstance(text, str) or not text:
        return False

    letter_count = 0
    devanagari_count = 0
    for ch in text:
        if ch.isalpha():
            letter_count += 1
            if _DEVANAGARI_START <= ch <= _DEVANAGARI_END:
                devanagari_count += 1

    if letter_count == 0:
        return False
    return (devanagari_count / letter_count) > 0.5
