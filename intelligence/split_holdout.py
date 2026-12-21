"""Split reviewed holdout feedback into locked dev and test CSVs without group leakage."""

from pathlib import Path
import sys
from typing import Any

import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from intelligence.text_groups import core_text

DEFAULT_HOLDOUT_PATH = _PROJECT_ROOT / "sample_data" / "labelled_holdout.csv"
DEFAULT_DEV_PATH = _PROJECT_ROOT / "sample_data" / "labelled_dev.csv"
DEFAULT_TEST_PATH = _PROJECT_ROOT / "sample_data" / "labelled_test.csv"
DEFAULT_README_PATH = _PROJECT_ROOT / "sample_data" / "README_TEST_LOCKED.txt"
RANDOM_STATE = 42

README_TEST_LOCKED_TEXT = (
    "LOCKED TEST SET\n"
    "===============\n"
    "sample_data/labelled_test.csv is the locked held-out test set.\n"
    "It must be evaluated ONCE at the very end and must NEVER be used for\n"
    "training, feature engineering, threshold selection, or model tuning.\n"
    "Use sample_data/labelled_dev.csv for iterative validation.\n"
)


def split_holdout(
    holdout_path: Path = DEFAULT_HOLDOUT_PATH,
    dev_path: Path = DEFAULT_DEV_PATH,
    test_path: Path = DEFAULT_TEST_PATH,
    readme_path: Path = DEFAULT_README_PATH,
    random_state: int = RANDOM_STATE,
) -> dict[str, Any]:
    """Validate reviewed holdout rows and split 50/50 by group into dev and test CSVs."""
    if test_path.exists():
        raise FileExistsError(
            f"Refusing to overwrite existing test file: {test_path}"
        )

    if not holdout_path.exists():
        raise FileNotFoundError(f"Holdout dataset not found: {holdout_path}")

    df = pd.read_csv(holdout_path, encoding="utf-8-sig")

    if "reviewed" not in df.columns:
        raise ValueError("Holdout CSV must contain a 'reviewed' column.")

    reviewed_norm = df["reviewed"].fillna("").astype(str).str.strip().str.lower()
    unreviewed_count = int((reviewed_norm != "yes").sum())
    if unreviewed_count > 0:
        raise ValueError(
            f"Cannot split holdout data: {unreviewed_count} row(s) have reviewed != 'yes'. "
            "Review all rows before creating labelled_dev.csv and labelled_test.csv."
        )

    for col in ("text", "true_sentiment"):
        if col not in df.columns:
            raise ValueError(f"Holdout CSV is missing required column: '{col}'")

    groups = df["text"].fillna("").astype(str).map(core_text)
    splitter = StratifiedGroupKFold(n_splits=2, shuffle=True, random_state=random_state)
    dev_idx, test_idx = next(splitter.split(df, df["true_sentiment"], groups))

    dev_df = df.iloc[dev_idx].reset_index(drop=True)
    test_df = df.iloc[test_idx].reset_index(drop=True)

    dev_path.parent.mkdir(parents=True, exist_ok=True)
    test_path.parent.mkdir(parents=True, exist_ok=True)
    readme_path.parent.mkdir(parents=True, exist_ok=True)

    dev_df.to_csv(dev_path, index=False, encoding="utf-8")
    test_df.to_csv(test_path, index=False, encoding="utf-8")
    readme_path.write_text(README_TEST_LOCKED_TEXT, encoding="utf-8")

    return {
        "dev_count": len(dev_df),
        "test_count": len(test_df),
        "dev_class_counts": dev_df["true_sentiment"].value_counts().to_dict(),
        "test_class_counts": test_df["true_sentiment"].value_counts().to_dict(),
        "dev_path": str(dev_path),
        "test_path": str(test_path),
        "readme_path": str(readme_path),
    }


def main() -> None:
    try:
        result = split_holdout()
    except (FileExistsError, FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    print(f"Wrote dev set ({result['dev_count']} rows): {result['dev_path']}")
    print(f"  Class counts: {result['dev_class_counts']}")
    print(f"Wrote test set ({result['test_count']} rows): {result['test_path']}")
    print(f"  Class counts: {result['test_class_counts']}")
    print(f"Wrote lock notice: {result['readme_path']}")


if __name__ == "__main__":
    main()
