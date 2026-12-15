import csv
from pathlib import Path


_SAMPLE_DATA_DIR = Path(__file__).resolve().parent.parent / "sample_data"


def _load_normalized_texts(csv_path: Path) -> set[str]:
    with csv_path.open(mode="r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        return {
            " ".join((row.get("text") or "").split()).lower()
            for row in reader
            if (row.get("text") or "").strip()
        }


def test_labelled_set_is_held_out_from_the_demo_data():
    holdout_texts = _load_normalized_texts(_SAMPLE_DATA_DIR / "labelled_holdout.csv")
    demo_texts = _load_normalized_texts(_SAMPLE_DATA_DIR / "demo_feedback.csv")
    labelled_texts = _load_normalized_texts(_SAMPLE_DATA_DIR / "labelled.csv")

    assert len(holdout_texts) >= 50
    assert holdout_texts.isdisjoint(demo_texts)
    assert holdout_texts.isdisjoint(labelled_texts)
