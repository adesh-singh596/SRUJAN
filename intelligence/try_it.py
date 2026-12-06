"""Manual smoke script to evaluate theme matching on sample_data/labelled.csv."""

import csv
from pathlib import Path
import sys
import time

# Ensure project root (built from __file__) is importable when run directly.
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from intelligence.analyze import analyze_explained

_LABELLED_CSV_PATH = _PROJECT_ROOT / "sample_data" / "labelled.csv"


def _shorten(value: str, max_len: int = 55) -> str:
    """Return a compact single-line preview of the input string."""
    single_line = " ".join(value.split())
    if len(single_line) <= max_len:
        return repr(single_line)
    return repr(single_line[: max_len - 3] + "...")


def _load_ten_samples(csv_path: Path) -> list[dict[str, str]]:
    """Read labelled.csv (read-only) and pick 10 varied rows across themes."""
    with csv_path.open(mode="r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))

    # Pick one row per theme, preferring Devanagari/Hinglish for a few themes.
    preferred_langs: dict[str, str] = {
        "app_performance": "hi",
        "app_features": "hi",
        "payment_failure": "hi_en",
        "food_quality": "hi_en",
    }
    selected_by_theme: dict[str, dict[str, str]] = {}

    for row in rows:
        theme = row["true_theme"]
        lang = row["language"]
        if theme in preferred_langs and lang == preferred_langs[theme]:
            selected_by_theme.setdefault(theme, row)

    for row in rows:
        theme = row["true_theme"]
        if theme not in selected_by_theme:
            selected_by_theme[theme] = row
        if len(selected_by_theme) == 10:
            break

    return list(selected_by_theme.values())[:10]


def main() -> None:
    """Run theme evaluation on 10 labelled CSV rows and benchmark 100 calls."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    samples = _load_ten_samples(_LABELLED_CSV_PATH)
    matches = 0

    for idx, row in enumerate(samples, start=1):
        text = row["text"]
        expected = row["true_theme"]
        result = analyze_explained(text)
        predicted = result["theme"]
        matched_kws = result["explanation"]["theme_keywords"]
        status = "OK" if predicted == expected else "MISMATCH"
        if status == "OK":
            matches += 1

        print(f"{idx:2d}. [{row['language']}] text={_shorten(text)}")
        print(
            f"    expected={expected} predicted={predicted} "
            f"keywords={matched_kws} -> {status}"
        )

    print(f"\nTotal matches: {matches}/{len(samples)}")

    total_calls = 100
    bench_start = time.perf_counter()
    for i in range(total_calls):
        analyze_explained(samples[i % len(samples)]["text"])
    avg_ms = ((time.perf_counter() - bench_start) * 1000) / total_calls
    print(f"Average over {total_calls} calls: {avg_ms:.4f} ms/call")


if __name__ == "__main__":
    main()
