"""Standalone offline training and 5-fold CV evaluation for TF-IDF + Logistic Regression sentiment."""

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
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import Pipeline

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

DEFAULT_DATA_PATH = _PROJECT_ROOT / "sample_data" / "labelled.csv"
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


def evaluate_models(df: pd.DataFrame, random_state: int = RANDOM_STATE) -> dict[str, Any]:
    """Run stratified 5-fold CV with out-of-fold predictions for LR and DummyClassifier."""
    X = df["text"]
    y = df["true_sentiment"]

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=random_state)

    lr_pipeline = build_sentiment_pipeline(random_state=random_state)
    lr_oof = cross_val_predict(lr_pipeline, X, y, cv=cv)

    dummy = DummyClassifier(strategy="most_frequent", random_state=random_state)
    dummy_oof = cross_val_predict(dummy, X, y, cv=cv)

    return {
        "logistic_regression": _compute_metrics(y, lr_oof),
        "dummy_most_frequent": _compute_metrics(y, dummy_oof),
    }


def train_and_save_model(
    data_path: Path = DEFAULT_DATA_PATH,
    model_path: Path = DEFAULT_MODEL_PATH,
    random_state: int = RANDOM_STATE,
) -> dict[str, Any]:
    """Clean dataset, run 5-fold CV evaluation, train final Pipeline on all valid rows, and save."""
    df, excluded_count = load_and_clean_dataset(data_path)
    eval_results = evaluate_models(df, random_state=random_state)

    final_pipeline = build_sentiment_pipeline(random_state=random_state)
    final_pipeline.fit(df["text"], df["true_sentiment"])

    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(final_pipeline, model_path)

    return {
        "valid_records": len(df),
        "excluded_records": excluded_count,
        "class_counts": df["true_sentiment"].value_counts().to_dict(),
        "evaluation": eval_results,
        "model_path": str(model_path),
    }


def main() -> None:
    results = train_and_save_model()
    lr = results["evaluation"]["logistic_regression"]
    dummy = results["evaluation"]["dummy_most_frequent"]

    print(f"Valid records: {results['valid_records']} (excluded: {results['excluded_records']})")
    print(f"Class distribution: {results['class_counts']}")
    print("\n--- Stratified 5-Fold Out-of-Fold Evaluation ---")
    print(
        f"TF-IDF + LogisticRegression -> "
        f"Accuracy: {lr['accuracy']:.4f}, "
        f"Macro Precision: {lr['macro_precision']:.4f}, "
        f"Macro Recall: {lr['macro_recall']:.4f}, "
        f"Macro F1: {lr['macro_f1']:.4f}"
    )
    print(
        f"DummyClassifier (most_frequent) -> "
        f"Accuracy: {dummy['accuracy']:.4f}, "
        f"Macro Precision: {dummy['macro_precision']:.4f}, "
        f"Macro Recall: {dummy['macro_recall']:.4f}, "
        f"Macro F1: {dummy['macro_f1']:.4f}"
    )
    print("\nPer-class report (TF-IDF + LogisticRegression):")
    print(lr["report_text"])
    print(f"Confusion matrix (rows=true, cols=pred, labels={list(VALID_CLASSES)}):")
    print(lr["confusion_matrix"])
    print(
        "\nLimitations: Dataset has only 100 records and is heavily imbalanced "
        "(65 negative, 21 neutral, 14 positive) across multiple languages; "
        "small minority folds lead to high variance."
    )
    print(f"Saved final pipeline to: {results['model_path']}")


if __name__ == "__main__":
    main()
