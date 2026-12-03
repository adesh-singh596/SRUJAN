"""Manual smoke script to map 10 sample sentences to taxonomy themes."""

from pathlib import Path
import sys

# Ensure project root (built from __file__) is importable when run directly.
_PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from intelligence.analyze import analyze_explained


def _shorten(value: str, max_len: int = 58) -> str:
    """Return a compact single-line preview of the input string."""
    single_line = " ".join(value.split())
    if len(single_line) <= max_len:
        return repr(single_line)
    return repr(single_line[: max_len - 3] + "...")


def main() -> None:
    """Run analyze_explained on 10 sample sentences and print theme mappings."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    samples: list[str] = [
        "My payment failed twice and the billing invoice is wrong.",
        "The dashboard is very slow to load and freezes during search.",
        "I cannot log in because password reset gives an error.",
        "Love the clean layout and easy navigation in the new UI.",
        "Customer support responded quickly and resolved my issue.",
        "Please add dark mode and push notification reminders.",
        "How do I export the monthly report to CSV or PDF?",
        "The mobile app crashes on Android right after login.",
        "Two-factor security authentication would make accounts safer.",
        "The weather outside is sunny and pleasant today.",
    ]

    for idx, text in enumerate(samples, start=1):
        result = analyze_explained(text)
        theme_kws = result["explanation"]["theme_keywords"]
        print(f"{idx:2d}. input={_shorten(text)}")
        print(
            f"    theme={result['theme']} theme_keywords={theme_kws} | "
            f"category={result['category']} sentiment={result['sentiment']} "
            f"conf={result['confidence']}"
        )


if __name__ == "__main__":
    main()
