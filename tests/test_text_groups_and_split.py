"""Tests for core_text grouping, holdout splitting, and overlap/leakage guards."""

from pathlib import Path

import pandas as pd
import pytest

from intelligence.split_holdout import split_holdout
from intelligence.text_groups import core_text
from intelligence.train_sentiment import (
    check_no_holdout_overlap,
    train_and_save_model,
)


def test_core_text_groups_near_duplicate_templates():
    """core_text strips greetings, trailing boilerplate, emoji, punctuation, and extra spaces."""
    a = core_text("Hi, delivery was late Please look into this.")
    b = core_text("Delivery was late")
    assert a == b == "delivery was late"

    assert core_text("Hello team, app crashed!! 😡 Please check.") == "app crashed"
    assert core_text("FYI: food was cold, this happened twice!") == "food was cold"
    assert core_text("Dear team - wrong item sent, second time this week") == "wrong item sent"
    assert core_text("Hello,   refund   pending...   kindly look") == "refund pending"


def _make_holdout_csv(path: Path, reviewed: str = "yes") -> None:
    rows = [
        # Duplicate group 1 (negative)
        {"text": "Hi, delivery was late Please look into this.", "true_sentiment": "negative", "reviewed": reviewed},
        {"text": "Delivery was late", "true_sentiment": "negative", "reviewed": reviewed},
        # Other negative groups
        {"text": "Food arrived cold and soggy", "true_sentiment": "negative", "reviewed": reviewed},
        {"text": "Rider was rude at the gate", "true_sentiment": "negative", "reviewed": reviewed},
        {"text": "Payment failed twice at checkout", "true_sentiment": "negative", "reviewed": reviewed},
        # Positive groups
        {"text": "Great service and fast delivery", "true_sentiment": "positive", "reviewed": reviewed},
        {"text": "Loved the hot biryani", "true_sentiment": "positive", "reviewed": reviewed},
        {"text": "Polite rider and neat packaging", "true_sentiment": "positive", "reviewed": reviewed},
        {"text": "Super smooth UPI checkout", "true_sentiment": "positive", "reviewed": reviewed},
        # Neutral groups
        {"text": "Please share the GST invoice", "true_sentiment": "neutral", "reviewed": reviewed},
        {"text": "How do I change my saved address?", "true_sentiment": "neutral", "reviewed": reviewed},
        {"text": "Order delivered as expected", "true_sentiment": "neutral", "reviewed": reviewed},
        {"text": "Can you add cash on delivery?", "true_sentiment": "neutral", "reviewed": reviewed},
    ]
    pd.DataFrame(rows).to_csv(path, index=False, encoding="utf-8")


def test_split_holdout_keeps_groups_together_and_writes_readme(tmp_path: Path):
    """split_holdout keeps same core_text on one side and writes README_TEST_LOCKED.txt."""
    holdout_path = tmp_path / "labelled_holdout.csv"
    dev_path = tmp_path / "labelled_dev.csv"
    test_path = tmp_path / "labelled_test.csv"
    readme_path = tmp_path / "README_TEST_LOCKED.txt"
    _make_holdout_csv(holdout_path, reviewed="yes")

    result = split_holdout(
        holdout_path=holdout_path,
        dev_path=dev_path,
        test_path=test_path,
        readme_path=readme_path,
        random_state=42,
    )

    assert dev_path.exists()
    assert test_path.exists()
    assert readme_path.exists()
    assert "evaluated once" in readme_path.read_text(encoding="utf-8").lower()
    assert result["dev_count"] + result["test_count"] == 13

    dev_df = pd.read_csv(dev_path)
    test_df = pd.read_csv(test_path)
    dev_groups = set(dev_df["text"].map(core_text))
    test_groups = set(test_df["text"].map(core_text))
    assert dev_groups.isdisjoint(test_groups)


def test_split_holdout_never_overwrites_existing_test_file(tmp_path: Path):
    """split_holdout refuses to overwrite an existing labelled_test.csv."""
    holdout_path = tmp_path / "labelled_holdout.csv"
    dev_path = tmp_path / "labelled_dev.csv"
    test_path = tmp_path / "labelled_test.csv"
    readme_path = tmp_path / "README_TEST_LOCKED.txt"
    _make_holdout_csv(holdout_path, reviewed="yes")
    test_path.write_text("do-not-overwrite\n", encoding="utf-8")

    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        split_holdout(
            holdout_path=holdout_path,
            dev_path=dev_path,
            test_path=test_path,
            readme_path=readme_path,
        )

    assert test_path.read_text(encoding="utf-8") == "do-not-overwrite\n"
    assert not dev_path.exists()


def test_split_holdout_rejects_unreviewed_rows(tmp_path: Path):
    """split_holdout fails clearly if any row has reviewed != 'yes'."""
    holdout_path = tmp_path / "labelled_holdout.csv"
    _make_holdout_csv(holdout_path, reviewed="no")

    with pytest.raises(ValueError, match="reviewed != 'yes'"):
        split_holdout(
            holdout_path=holdout_path,
            dev_path=tmp_path / "labelled_dev.csv",
            test_path=tmp_path / "labelled_test.csv",
            readme_path=tmp_path / "README_TEST_LOCKED.txt",
        )


def test_overlap_assertion_fires_on_leaked_row(tmp_path: Path):
    """check_no_holdout_overlap and train_and_save_model reject leaked dev/test rows."""
    train_df = pd.DataFrame(
        [
            {"text": "  Delivery   was VERY late  ", "true_sentiment": "negative"},
            {"text": "Great food", "true_sentiment": "positive"},
        ]
    )
    dev_path = tmp_path / "labelled_dev.csv"
    test_path = tmp_path / "labelled_test.csv"
    pd.DataFrame([{"text": "delivery was very late", "true_sentiment": "negative"}]).to_csv(
        dev_path, index=False
    )
    pd.DataFrame([{"text": "completely unseen text", "true_sentiment": "positive"}]).to_csv(
        test_path, index=False
    )

    with pytest.raises(ValueError, match="labelled_dev.csv"):
        check_no_holdout_overlap(train_df, holdout_paths=(dev_path, test_path))

    # Also verify train_and_save_model aborts before training when test overlaps.
    train_csv = tmp_path / "train.csv"
    model_path = tmp_path / "model.joblib"
    pd.DataFrame(
        [
            {"text": "Completely unseen text", "true_sentiment": "positive"},
            {"text": "Food was cold", "true_sentiment": "negative"},
        ]
    ).to_csv(train_csv, index=False)

    with pytest.raises(ValueError, match="labelled_test.csv"):
        train_and_save_model(
            data_path=train_csv,
            model_path=model_path,
            holdout_paths=(dev_path, test_path),
        )
    assert not model_path.exists()


def test_train_sentiment_grouped_cv_extra_data_and_eval_file(tmp_path: Path, capsys, monkeypatch):
    """train_sentiment supports --extra-data, --eval-file, and prints grouped CV label."""
    import intelligence.train_sentiment as ts

    base_csv = tmp_path / "base.csv"
    extra_csv = tmp_path / "extra.csv"
    eval_csv = tmp_path / "eval.csv"
    model_path = tmp_path / "model.joblib"

    base_rows = [
        {"text": f"Bad delivery number {i}", "true_sentiment": "negative"} for i in range(6)
    ] + [
        {"text": f"Great meal number {i}", "true_sentiment": "positive"} for i in range(6)
    ] + [
        {"text": f"Where is invoice {i}?", "true_sentiment": "neutral"} for i in range(6)
    ]
    extra_rows = [
        {"text": "Food was awesome and fresh", "true_sentiment": "positive"},
        {"text": "Order arrived very late", "true_sentiment": "negative"},
    ]
    eval_rows = [
        {"text": "Super fast delivery", "true_sentiment": "positive"},
        {"text": "App crashed at checkout", "true_sentiment": "negative"},
    ]
    pd.DataFrame(base_rows).to_csv(base_csv, index=False)
    pd.DataFrame(extra_rows).to_csv(extra_csv, index=False)
    pd.DataFrame(eval_rows).to_csv(eval_csv, index=False)

    orig_fn = ts.train_and_save_model
    monkeypatch.setattr(
        ts,
        "train_and_save_model",
        lambda extra_data_paths=None, eval_file=None: orig_fn(
            data_path=base_csv,
            model_path=model_path,
            extra_data_paths=extra_data_paths,
            eval_file=eval_file,
            holdout_paths=(),
        ),
    )

    ts.main(["--extra-data", str(extra_csv), "--eval-file", str(eval_csv)])
    out = capsys.readouterr().out
    assert "grouped CV (no template leakage)" in out
    assert "Valid records: 20" in out
    assert f"Evaluation on {eval_csv}" in out
    assert model_path.exists()

