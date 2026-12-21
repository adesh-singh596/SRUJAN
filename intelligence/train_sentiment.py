"""Standalone offline training and 5-fold grouped CV evaluation for TF-IDF + Logistic Regression sentiment."""

import argparse
from pathlib import Path
import sys
from typing import Any

import joblib
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import StratifiedGroupKFold, cross_val_predict
from sklearn.pipeline import Pipeline

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from intelligence.text_groups import core_text

DEFAULT_DATA_PATH = _PROJECT_ROOT / "sample_data" / "labelled.csv"
DEFAULT_DEV_PATH = _PROJECT_ROOT / "sample_data" / "labelled_dev.csv"
DEFAULT_TEST_PATH = _PROJECT_ROOT / "sample_data" / "labelled_test.csv"
DEFAULT_MODEL_PATH = _PROJECT_ROOT / "intelligence" / "models" / "sentiment_tfidf_lr.joblib"

VALID_CLASSES: tuple[str, ...] = ("negative", "neutral", "positive")
REQUIRED_COLUMNS: tuple[str, ...] = ("text", "true_sentiment")
RANDOM_STATE = 42


def load_and_clean_dataset(csv_path: Path = DEFAULT_DATA_PATH) -> tuple[pd.DataFrame, int]:
    """Load labelled CSV, validate required columns/labels, and drop invalid/empty rows."""
    if not csv_path.exists():
        raise FileNotFoundError(f"Dataset not found: {csv_path}")

    df = pd.read_csv(csv_path, encoding="utf-8-sig")
    missing_cols = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing_cols:
        raise ValueError(f"Missing required column(s): {', '.join(missing_cols)}")

    total_rows = len(df)
    cleaned = df.loc[:, ["text", "true_sentiment"]].copy()
    cleaned["text"] = cleaned["text"].fillna("").astype(str).str.strip()
    cleaned["true_sentiment"] = (
        cleaned["true_sentiment"].fillna("").astype(str).str.strip().str.lower()
    )

    valid_mask = (cleaned["text"] != "") & (cleaned["true_sentiment"].isin(VALID_CLASSES))
    valid_df = cleaned.loc[valid_mask].reset_index(drop=True)
    excluded_count = total_rows - len(valid_df)

    if valid_df.empty:
        raise ValueError("No valid labelled records remain after cleaning.")

    return valid_df, excluded_count


def build_sentiment_pipeline(random_state: int = RANDOM_STATE) -> Pipeline:
    """Build a reproducible TF-IDF (1-2 word n-grams) + balanced Logistic Regression pipeline."""
    return Pipeline(
        steps=[
            (
                "tfidf",
                TfidfVectorizer(
                    ngram_range=(1, 2),
                    lowercase=True,
                ),
            ),
            (
                "clf",
                LogisticRegression(
                    class_weight="balanced",
                    max_iter=1000,
                    random_state=random_state,
                ),
            ),
        ]
    )


def _compute_metrics(y_true: pd.Series, y_pred: Any) -> dict[str, Any]:
    """Compute overall, macro, per-class metrics, and confusion matrix."""
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "macro_precision": float(precision_score(y_true, y_pred, average="macro", zero_division=0)),
        "macro_recall": float(recall_score(y_true, y_pred, average="macro", zero_division=0)),
        "macro_f1": float(f1_score(y_true, y_pred, average="macro", zero_division=0)),
        "report": classification_report(
            y_true,
            y_pred,
            labels=list(VALID_CLASSES),
            zero_division=0,
            output_dict=True,
        ),
        "report_text": classification_report(
            y_true,
            y_pred,
            labels=list(VALID_CLASSES),
            zero_division=0,
            digits=4,
        ),
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=list(VALID_CLASSES)),
    }


def _normalize_text(text: str) -> str:
    """Normalize text by collapsing whitespace and lowercasing."""
    return " ".join(str(text).split()).lower()


def check_no_holdout_overlap(
    train_df: pd.DataFrame,
    holdout_paths: tuple[Path, ...] = (DEFAULT_DEV_PATH, DEFAULT_TEST_PATH),
) -> None:
    """Raise ValueError if any normalised training text appears in labelled_dev or labelled_test."""
    train_texts = {_normalize_text(t) for t in train_df["text"] if str(t).strip()}
    overlaps: list[str] = []

    for holdout_path in holdout_paths:
        if not holdout_path.exists():
            continue
        holdout_df = pd.read_csv(holdout_path, encoding="utf-8-sig")
        if "text" not in holdout_df.columns:
            continue
        holdout_texts = {
            _normalize_text(t)
            for t in holdout_df["text"].fillna("").astype(str)
            if t.strip()
        }
        matched = sorted(train_texts & holdout_texts)
        if matched:
            overlaps.append(f"{holdout_path.name}: {matched}")

    if overlaps:
        raise ValueError(
            "Training data overlaps with held-out evaluation set(s): " + "; ".join(overlaps)
        )


def evaluate_models(df: pd.DataFrame, random_state: int = RANDOM_STATE) -> dict[str, Any]:
    """Run stratified 5-fold grouped CV (by core_text) for LR and DummyClassifier."""
    X = df["text"]
    y = df["true_sentiment"]
    groups = df["text"].map(core_text)

    cv = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=random_state)

    lr_pipeline = build_sentiment_pipeline(random_state=random_state)
    lr_oof = cross_val_predict(lr_pipeline, X, y, groups=groups, cv=cv)

    dummy = DummyClassifier(strategy="most_frequent", random_state=random_state)
    dummy_oof = cross_val_predict(dummy, X, y, groups=groups, cv=cv)

    return {
        "logistic_regression": _compute_metrics(y, lr_oof),
        "dummy_most_frequent": _compute_metrics(y, dummy_oof),
    }


def train_and_save_model(
    data_path: Path = DEFAULT_DATA_PATH,
    model_path: Path = DEFAULT_MODEL_PATH,
    random_state: int = RANDOM_STATE,
    extra_data_paths: list[Path] | None = None,
    eval_file: Path | None = None,
    holdout_paths: tuple[Path, ...] = (DEFAULT_DEV_PATH, DEFAULT_TEST_PATH),
) -> dict[str, Any]:
    """Clean dataset, check holdout overlap, run grouped 5-fold CV, train final Pipeline, and save."""
    df, excluded_count = load_and_clean_dataset(data_path)
    if extra_data_paths:
        extra_frames = [df]
        for extra_path in extra_data_paths:
            extra_df, extra_excluded = load_and_clean_dataset(extra_path)
            extra_frames.append(extra_df)
            excluded_count += extra_excluded
        df = pd.concat(extra_frames, ignore_index=True)

    check_no_holdout_overlap(df, holdout_paths=holdout_paths)
    eval_results = evaluate_models(df, random_state=random_state)

    final_pipeline = build_sentiment_pipeline(random_state=random_state)
    final_pipeline.fit(df["text"], df["true_sentiment"])

    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(final_pipeline, model_path)

    eval_file_metrics: dict[str, Any] | None = None
    if eval_file is not None:
        eval_df, _ = load_and_clean_dataset(eval_file)
        eval_preds = final_pipeline.predict(eval_df["text"])
        eval_file_metrics = _compute_metrics(eval_df["true_sentiment"], eval_preds)

    return {
        "valid_records": len(df),
        "excluded_records": excluded_count,
        "class_counts": df["true_sentiment"].value_counts().to_dict(),
        "evaluation": eval_results,
        "eval_file_metrics": eval_file_metrics,
        "model_path": str(model_path),
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Train and evaluate TF-IDF + LR sentiment model.")
    parser.add_argument(
        "--extra-data",
        nargs="+",
        type=Path,
        default=[],
        help="One or more extra CSV files (with text, true_sentiment) to add to the training set.",
    )
    parser.add_argument(
        "--eval-file",
        type=Path,
        default=None,
        help="Optional labelled CSV file to evaluate the trained model on.",
    )
    args = parser.parse_args(argv)

    try:
        results = train_and_save_model(
            extra_data_paths=args.extra_data,
            eval_file=args.eval_file,
        )
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    lr = results["evaluation"]["logistic_regression"]
    dummy = results["evaluation"]["dummy_most_frequent"]

    print(f"Valid records: {results['valid_records']} (excluded: {results['excluded_records']})")
    print(f"Class distribution: {results['class_counts']}")
    print("\n--- Stratified 5-Fold Out-of-Fold Evaluation — grouped CV (no template leakage) ---")
    print(
        f"TF-IDF + LogisticRegression (grouped CV (no template leakage)) -> "
        f"Accuracy: {lr['accuracy']:.4f}, "
        f"Macro Precision: {lr['macro_precision']:.4f}, "
        f"Macro Recall: {lr['macro_recall']:.4f}, "
        f"Macro F1: {lr['macro_f1']:.4f}"
    )
    print(
        f"DummyClassifier (most_frequent, grouped CV (no template leakage)) -> "
        f"Accuracy: {dummy['accuracy']:.4f}, "
        f"Macro Precision: {dummy['macro_precision']:.4f}, "
        f"Macro Recall: {dummy['macro_recall']:.4f}, "
        f"Macro F1: {dummy['macro_f1']:.4f}"
    )
    print("\nPer-class report (TF-IDF + LogisticRegression):")
    print(lr["report_text"])
    print(f"Confusion matrix (rows=true, cols=pred, labels={list(VALID_CLASSES)}):")
    print(lr["confusion_matrix"])
    if results["eval_file_metrics"] is not None:
        ev = results["eval_file_metrics"]
        print(f"\n--- Evaluation on {args.eval_file} ---")
        print(
            f"Accuracy: {ev['accuracy']:.4f}, "
            f"Macro Precision: {ev['macro_precision']:.4f}, "
            f"Macro Recall: {ev['macro_recall']:.4f}, "
            f"Macro F1: {ev['macro_f1']:.4f}"
        )
        print(ev["report_text"])
    print(
        "\nLimitations: Dataset has only 100 records and is heavily imbalanced "
        "(65 negative, 21 neutral, 14 positive) across multiple languages; "
        "small minority folds lead to high variance."
    )
    print(f"Saved final pipeline to: {results['model_path']}")


if __name__ == "__main__":
    main()
