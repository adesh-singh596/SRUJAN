"""Offline accuracy evaluation script for intelligence.analyze()."""

from collections import Counter
import csv
from pathlib import Path
import sys
import time

# Build project root from __file__ so imports and default paths work from any folder.
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from intelligence.analyze import analyze

_DEFAULT_CSV_PATH = _PROJECT_ROOT / "sample_data" / "labelled.csv"
_HOLDOUT_CSV_PATH = _PROJECT_ROOT / "sample_data" / "labelled_holdout.csv"
_REQUIRED_COLUMNS = ("text", "true_category", "true_sentiment", "true_theme")
_TASKS = (
    ("category", "true_category"),
    ("sentiment", "true_sentiment"),
    ("theme", "true_theme"),
)


def detect_script_group(text: str) -> str:
    """Return 'Devanagari' if >50% of letters are Devanagari, otherwise 'Latin'."""
    letter_count = 0
    devanagari_count = 0
    for ch in text:
        if ch.isalpha():
            letter_count += 1
            if "\u0900" <= ch <= "\u097f":
                devanagari_count += 1

    if letter_count > 0 and (devanagari_count / letter_count) > 0.5:
        return "Devanagari"
    return "Latin"


def shorten_text(text: str, max_len: int = 80) -> str:
    """Collapse whitespace to one line and truncate to at most max_len chars."""
    clean = " ".join(text.split())
    if len(clean) <= max_len:
        return clean
    return clean[: max_len - 3] + "..."


def load_labelled_rows(csv_path: Path) -> tuple[list[dict[str, str]], int] | None:
    """Read and validate the CSV file. Return (rows, skipped_empty) or None on error."""
    if not csv_path.exists():
        print(f"Error: CSV file not found: {csv_path}")
        return None
    if not csv_path.is_file():
        print(f"Error: Path is not a file: {csv_path}")
        return None

    try:
        with csv_path.open(mode="r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames is None:
                missing_list = ", ".join(_REQUIRED_COLUMNS)
                print(
                    f"Error: CSV file is empty or missing a header row. "
                    f"Missing required columns: {missing_list}"
                )
                return None

            missing_cols = [
                col for col in _REQUIRED_COLUMNS if col not in reader.fieldnames
            ]
            if missing_cols:
                print(
                    "Error: CSV is missing required column(s): "
                    + ", ".join(missing_cols)
                )
                return None

            rows: list[dict[str, str]] = []
            skipped_empty = 0
            for raw_row in reader:
                text = raw_row.get("text")
                if text is None or not text.strip():
                    skipped_empty += 1
                    continue

                rows.append(
                    {
                        "text": text,
                        "true_category": (raw_row.get("true_category") or "").strip(),
                        "true_sentiment": (raw_row.get("true_sentiment") or "").strip(),
                        "true_theme": (raw_row.get("true_theme") or "").strip(),
                        "reviewed": (raw_row.get("reviewed") or "").strip(),
                    }
                )
    except (OSError, UnicodeError, csv.Error) as exc:
        print(f"Error: Could not read CSV file '{csv_path}': {exc}")
        return None

    return rows, skipped_empty


def run_evaluation(rows: list[dict[str, str]]) -> dict:
    """Run analyze() on every row, tracking predictions, errors, and runtime."""
    evaluated: list[dict[str, str]] = []
    exception_count = 0
    total_seconds = 0.0

    for row in rows:
        text = row["text"]
        start = time.perf_counter()
        try:
            prediction = analyze(text)
            elapsed = time.perf_counter() - start
            total_seconds += elapsed
        except Exception as exc:
            elapsed = time.perf_counter() - start
            total_seconds += elapsed
            exception_count += 1
            print(f"Warning: analyze() failed on row ({shorten_text(text, 50)}): {exc}")
            continue

        evaluated.append(
            {
                "text": text,
                "script_group": detect_script_group(text),
                "true_category": row["true_category"],
                "true_sentiment": row["true_sentiment"],
                "true_theme": row["true_theme"],
                "pred_category": str(prediction.get("category", "uncertain")),
                "pred_sentiment": str(prediction.get("sentiment", "uncertain")),
                "pred_theme": str(prediction.get("theme", "uncertain")),
            }
        )

    attempted = len(rows)
    avg_ms = (total_seconds * 1000.0 / attempted) if attempted > 0 else 0.0

    return {
        "records": evaluated,
        "exception_count": exception_count,
        "avg_ms": avg_ms,
    }


def compute_class_metrics(
    y_true: list[str], y_pred: list[str]
) -> tuple[list[dict], float, float, float]:
    """Compute per-class precision/recall/F1/support and overall summary stats."""
    total = len(y_true)
    classes = sorted(set(y_true) | set(y_pred))
    per_class: list[dict] = []

    for label in classes:
        tp = sum(1 for t, p in zip(y_true, y_pred) if t == label and p == label)
        fp = sum(1 for t, p in zip(y_true, y_pred) if t != label and p == label)
        fn = sum(1 for t, p in zip(y_true, y_pred) if t == label and p != label)
        support = tp + fn

        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (
            (2.0 * precision * recall) / (precision + recall)
            if (precision + recall) > 0
            else 0.0
        )

        per_class.append(
            {
                "label": label,
                "precision": precision,
                "recall": recall,
                "f1": f1,
                "support": support,
            }
        )

    correct = sum(1 for t, p in zip(y_true, y_pred) if t == p)
    accuracy = (correct / total) if total > 0 else 0.0
    macro_f1 = (
        sum(item["f1"] for item in per_class) / len(per_class)
        if per_class
        else 0.0
    )
    uncertain_count = sum(1 for p in y_pred if p == "uncertain")
    uncertain_pct = (uncertain_count / total * 100.0) if total > 0 else 0.0

    return per_class, accuracy, macro_f1, uncertain_pct


def print_task_section(
    task_name: str,
    texts: list[str],
    y_true: list[str],
    y_pred: list[str],
) -> list[dict]:
    """Print metrics, honest split, top mistakes, and sample errors for one task."""
    per_class, accuracy, macro_f1, uncertain_pct = compute_class_metrics(y_true, y_pred)
    total = len(y_true)
    correct_all = sum(1 for t, p in zip(y_true, y_pred) if t == p)

    committed_pairs = [(t, p) for t, p in zip(y_true, y_pred) if p != "uncertain"]
    committed_total = len(committed_pairs)
    committed_correct = sum(1 for t, p in committed_pairs if t == p)
    committed_acc = (
        (committed_correct / committed_total) if committed_total > 0 else 0.0
    )

    print("=" * 78)
    print(f"TASK: {task_name.upper()}")
    print("=" * 78)

    label_width = max([len(item["label"]) for item in per_class] + [len("Class")]) + 2
    header = (
        f"{'Class':<{label_width}}"
        f"{'Precision':>10}"
        f"{'Recall':>10}"
        f"{'F1':>10}"
        f"{'Support':>10}"
    )
    print(header)
    print("-" * len(header))
    for item in per_class:
        print(
            f"{item['label']:<{label_width}}"
            f"{item['precision']:>10.3f}"
            f"{item['recall']:>10.3f}"
            f"{item['f1']:>10.3f}"
            f"{item['support']:>10d}"
        )

    print()
    print(f"Overall accuracy : {accuracy * 100:.1f}% ({correct_all}/{total})")
    print(f"Macro-average F1 : {macro_f1:.3f}")
    print(
        f"Uncertain rate   : {uncertain_pct:.1f}% "
        f"({total - committed_total}/{total})"
    )
    print()
    print("Honest split:")
    print(f"  Accuracy on all rows                            : {accuracy * 100:.1f}% ({correct_all}/{total})")
    print(
        f"  Accuracy when the system commits to an answer   : "
        f"{committed_acc * 100:.1f}% ({committed_correct}/{committed_total})"
    )

    # Top 10 most frequent mistakes: (expected, predicted, count)
    mistakes = Counter(
        (t, p) for t, p in zip(y_true, y_pred) if t != p
    ).most_common(10)
    print()
    print("Top 10 most frequent mistakes (expected, predicted, count):")
    if not mistakes:
        print("  None")
    else:
        for (expected, predicted), count in mistakes:
            print(f"  ({expected}, {predicted}, {count})")

    # Up to 10 misclassified example rows: (shortened text, expected, predicted)
    misclassified = [
        (shorten_text(text, 80), t, p)
        for text, t, p in zip(texts, y_true, y_pred)
        if t != p
    ][:10]
    print()
    print("Sample misclassified rows (up to 10) [text, expected, predicted]:")
    if not misclassified:
        print("  None")
    else:
        for idx, (short_txt, expected, predicted) in enumerate(misclassified, start=1):
            print(f"  {idx:2d}. ({short_txt!r}, {expected}, {predicted})")

    print()
    return per_class


def print_language_group_section(records: list[dict[str, str]]) -> None:
    """Print category, sentiment, and theme accuracy split by script group."""
    print("=" * 78)
    print("ACCURACY BY LANGUAGE GROUP (Devanagari vs Latin)")
    print("=" * 78)

    header = (
        f"{'Group':<14}"
        f"{'Rows':>8}"
        f"{'Category':>14}"
        f"{'Sentiment':>14}"
        f"{'Theme':>14}"
    )
    print(header)
    print("-" * len(header))

    for group_name in ("Latin", "Devanagari"):
        group_rows = [r for r in records if r["script_group"] == group_name]
        count = len(group_rows)
        if count == 0:
            print(
                f"{group_name:<14}"
                f"{0:>8d}"
                f"{'0.0%':>14}"
                f"{'0.0%':>14}"
                f"{'0.0%':>14}"
            )
            continue

        cat_acc = (
            sum(1 for r in group_rows if r["true_category"] == r["pred_category"])
            / count
            * 100.0
        )
        sent_acc = (
            sum(1 for r in group_rows if r["true_sentiment"] == r["pred_sentiment"])
            / count
            * 100.0
        )
        theme_acc = (
            sum(1 for r in group_rows if r["true_theme"] == r["pred_theme"])
            / count
            * 100.0
        )

        print(
            f"{group_name:<14}"
            f"{count:>8d}"
            f"{f'{cat_acc:.1f}%':>14}"
            f"{f'{sent_acc:.1f}%':>14}"
            f"{f'{theme_acc:.1f}%':>14}"
        )

    print()


def print_weakest_classes_section(task_metrics: dict[str, list[dict]]) -> None:
    """Print the 3 weakest classes (lowest F1 with support >= 3) for each task."""
    print("=" * 78)
    print("3 WEAKEST CLASSES PER TASK (lowest F1 with support >= 3)")
    print("=" * 78)

    for task_name, per_class in task_metrics.items():
        eligible = [item for item in per_class if item["support"] >= 3]
        weakest = sorted(eligible, key=lambda item: (item["f1"], item["label"]))[:3]
        print(f"{task_name.capitalize()}:")
        if not weakest:
            print("  No classes with support >= 3.")
            continue
        for item in weakest:
            print(
                f"  - {item['label']:<20} "
                f"F1={item['f1']:.3f}  "
                f"P={item['precision']:.3f}  "
                f"R={item['recall']:.3f}  "
                f"support={item['support']}"
            )
    print()


def print_holdout_summary(rows: list[dict[str, str]], records: list[dict[str, str]]) -> None:
    """Print holdout accuracy summary, uncertain counts, and unreviewed warning."""
    total = len(records)
    unreviewed = sum(1 for r in rows if r.get("reviewed", "").lower() == "no")

    print("=" * 78)
    print("HOLDOUT SUMMARY")
    print("=" * 78)
    if unreviewed > 0:
        print(
            f"WARNING: {unreviewed} of {len(rows)} row(s) still have reviewed = \"no\" "
            "(draft labels; review before treating as final)."
        )

    for task_name, true_col in _TASKS:
        pred_col = f"pred_{task_name}"
        correct = sum(1 for r in records if r[true_col] == r[pred_col])
        uncertain = sum(1 for r in records if r[pred_col] == "uncertain")
        acc_pct = (correct / total * 100.0) if total > 0 else 0.0
        print(
            f"{task_name.capitalize():<10} accuracy: {acc_pct:5.1f}% ({correct}/{total}) | "
            f"predicted uncertain: {uncertain}"
        )

    any_uncertain = sum(
        1
        for r in records
        if (
            r["pred_category"] == "uncertain"
            or r["pred_sentiment"] == "uncertain"
            or r["pred_theme"] == "uncertain"
        )
    )
    print(f"Rows with any field predicted uncertain: {any_uncertain}/{total}")
    print()


def main() -> int:
    """Parse arguments, run evaluation, and print the full accuracy report."""
    # Ensure UTF-8 printing works reliably on Windows terminals.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    if len(sys.argv) > 2:
        print("Usage: python intelligence/evaluate.py [--holdout | path/to/labelled.csv]")
        return 1

    holdout_mode = len(sys.argv) == 2 and sys.argv[1] == "--holdout"
    if holdout_mode:
        csv_path = _HOLDOUT_CSV_PATH
    else:
        csv_path = Path(sys.argv[1]) if len(sys.argv) == 2 else _DEFAULT_CSV_PATH

    loaded = load_labelled_rows(csv_path)
    if loaded is None:
        return 1

    rows, skipped_empty = loaded
    if not rows:
        print(
            f"Error: No non-empty text rows found in '{csv_path}' "
            f"(skipped {skipped_empty} empty row(s))."
        )
        return 1

    eval_result = run_evaluation(rows)
    records = eval_result["records"]
    exception_count = eval_result["exception_count"]
    avg_ms = eval_result["avg_ms"]

    print("FEEDBACK INTELLIGENCE EVALUATION REPORT")
    print(f"Input file         : {csv_path}")
    print(f"Rows loaded        : {len(rows)}")
    print(f"Empty rows skipped : {skipped_empty}")
    print(f"Analyze exceptions : {exception_count}")
    print(f"Rows evaluated     : {len(records)}")
    print()

    if not records:
        print("Error: All rows failed during analyze(); cannot compute metrics.")
        print(f"Average analysis time per row: {avg_ms:.3f} ms")
        print(
            "Note: results are on a small synthetic dataset (fictional company "
            "QuickBite) and are not a claim of real-world accuracy."
        )
        return 1

    texts = [r["text"] for r in records]
    task_metrics: dict[str, list[dict]] = {}

    for task_name, true_col in _TASKS:
        pred_col = f"pred_{task_name}"
        y_true = [r[true_col] for r in records]
        y_pred = [r[pred_col] for r in records]
        task_metrics[task_name] = print_task_section(task_name, texts, y_true, y_pred)

    print_language_group_section(records)
    print_weakest_classes_section(task_metrics)

    if holdout_mode:
        print_holdout_summary(rows, records)

    print(f"Average analysis time per row: {avg_ms:.3f} ms")
    print(
        "Note: results are on a small synthetic dataset (fictional company "
        "QuickBite) and are not a claim of real-world accuracy."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
