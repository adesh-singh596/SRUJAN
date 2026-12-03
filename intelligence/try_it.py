"""Manual smoke script to exercise intelligence.analyze_explained."""

from pathlib import Path
import sys
import time

# Ensure project root (built from __file__) is importable when run directly.
_PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from intelligence.analyze import analyze_explained


def _shorten(value: str | None, max_len: int = 60) -> str:
    """Return a compact single-line preview of the input value."""
    if value is None:
        return "None"
    single_line = " ".join(value.split())
    if len(single_line) <= max_len:
        return repr(single_line)
    return repr(single_line[: max_len - 3] + "...")


def main() -> None:
    """Run analyze_explained on six representative samples and print timings."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    long_text = " ".join(
        ["This feedback sample tests performance on long input text."] * 70
    )
    samples: list[tuple[str, str | None]] = [
        ("English", "The new dashboard loads fast and is easy to use."),
        ("Question", "How do I export my monthly feedback summary to CSV?"),
        ("Empty", ""),
        ("None", None),
        ("Hindi/Marathi", "ऐप बहुत अच्छा है लेकिन कभी-कभी धीरे चलता है।"),
        ("Long (500+ words)", long_text),
    ]

    for label, text in samples:
        start = time.perf_counter()
        result = analyze_explained(text)
        elapsed_ms = (time.perf_counter() - start) * 1000
        print(f"[{label}] input={_shorten(text)}")
        print(f"  result={result} ({elapsed_ms:.4f} ms)")


if __name__ == "__main__":
    main()
