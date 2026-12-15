"""
Tests for Member B's analyze() function (Contract 2). Owner: Member D.
Run:   pytest tests/test_analyze.py -v        (no API needed)

Contract 2:  analyze(text: str) -> {"category": str, "sentiment": str, "confidence": float, "theme": str}
  - themes come from sample_data/taxonomy.json, "uncertain" when unsure
  - must run in under 200 ms per record
  - pure function: no database, no API, no internet

If intelligence/analyze.py does not exist yet, every test here is SKIPPED (not failed).

These tests check the CONTRACT and basic honesty. They do not measure accuracy: that is
intelligence/evaluate.py on sample_data/labelled.csv.
labelled.csv is B's TRAINING set for the sentiment model, so numbers on it are in-sample. The honest numbers come from
sample_data/labelled_holdout.csv (500 rows that were never used for training or tuning).
"""
import socket
import statistics
import time

import pandas as pd
import pytest

from helpers import CATEGORIES, SAMPLE_DIR, SENTIMENTS

analyze_module = pytest.importorskip("intelligence.analyze", reason="Member B has not added intelligence/analyze.py yet")
analyze = analyze_module.analyze

REQUIRED_KEYS = {"category", "sentiment", "confidence", "theme"}


def assert_valid(result, taxonomy_ids):
    assert isinstance(result, dict), f"analyze() must return a dict, got {type(result)}"
    missing = REQUIRED_KEYS - set(result)
    assert not missing, f"missing keys {missing}: {result}"  # extra keys (for example 'rule') are allowed
    assert result["category"] in CATEGORIES, result["category"]
    assert result["sentiment"] in SENTIMENTS, result["sentiment"]
    assert isinstance(result["confidence"], (int, float)) and not isinstance(result["confidence"], bool)
    assert 0 <= result["confidence"] <= 1, result["confidence"]
    assert result["theme"] in taxonomy_ids | {"uncertain"}, f"theme '{result['theme']}' is not in taxonomy.json"


@pytest.fixture(scope="module")
def labelled():
    return pd.read_csv(SAMPLE_DIR / "labelled.csv", dtype=str, keep_default_na=False)


# ---------------------------------------------------------------- shape and values
def test_returns_the_contract_shape_for_every_labelled_text(labelled, taxonomy_ids):
    for text in labelled["text"]:
        assert_valid(analyze(text), taxonomy_ids)


# ---------------------------------------------------------------- speed and purity
def test_each_record_takes_under_200_ms(labelled):
    analyze("warm up")  # the first call may load word lists
    slowest = 0.0
    for text in labelled["text"]:
        start = time.perf_counter()
        analyze(text)
        slowest = max(slowest, time.perf_counter() - start)
    assert slowest < 0.2, f"slowest call took {slowest * 1000:.0f} ms (limit 200 ms)"


def test_same_input_gives_the_same_output(labelled):
    for text in list(labelled["text"])[:30]:
        assert analyze(text) == analyze(text), f"not deterministic for: {text}"


def test_works_with_the_network_switched_off(monkeypatch, taxonomy_ids):
    """Everything must run OFFLINE: any attempt to open a connection is turned into an error."""
    def no_network(*args, **kwargs):
        raise AssertionError("analyze() tried to use the network")
    monkeypatch.setattr(socket.socket, "connect", no_network)
    monkeypatch.setattr(socket, "create_connection", no_network)
    assert_valid(analyze("Checkout is very slow since the update."), taxonomy_ids)


# ---------------------------------------------------------------- never crash on strange input
STRANGE = [
    "", "   ", "\n\t", ".", "???", "😡😡😡", "👍",
    "खूप छान ॲप आहे!", "चेकआउट पेज खूप हळू चालतो",
    "<p>Checkout is slow</p>", "CHECKOUT IS VERY SLOW!!!", "a" * 5000,
    "Checkout slow " * 400, "12345 67890", "http://example.com/orders/123",
]


@pytest.mark.parametrize("text", STRANGE, ids=[repr(t[:20]) for t in STRANGE])
def test_strange_input_never_crashes(text, taxonomy_ids):
    assert_valid(analyze(text), taxonomy_ids)


@pytest.mark.parametrize("text", ["", "   ", "\n\t", ".", "😡😡😡", "12345 67890"])
def test_text_with_no_meaning_is_uncertain_not_guessed(text):
    r = analyze(text)
    assert r["theme"] == "uncertain", f"guessed theme '{r['theme']}' for {text!r}"
    assert r["sentiment"] in ("uncertain", "neutral"), f"guessed sentiment '{r['sentiment']}' for {text!r}"


# ---------------------------------------------------------------- the demo sentences
def test_the_star_demo_note():
    """The exact sentence the demo script tells visitors to type. Fix this before the exhibition if it fails."""
    r = analyze("Heard from three customers in Baner that the app keeps crashing since the update.")
    assert r["theme"] == "app_performance", r
    assert r["category"] in ("complaint", "bug"), r
    assert r["sentiment"] == "negative", r


@pytest.mark.parametrize("text, theme", [
    ("App bahut hang karta hai checkout par please dekho", "app_performance"),
    ("Refund abhi tak nahi aaya, 10 din ho gaye.", "refund_delay"),
    ("Payment fail ho gaya UPI se, paise kat gaye.", "payment_failure"),
    ("जेवण थंड आले", "food_quality"),
])
def test_hinglish_and_marathi_are_right_or_honestly_uncertain(text, theme):
    """A confident WRONG label is a failure. 'uncertain' is an acceptable answer."""
    r = analyze(text)
    assert r["theme"] in (theme, "uncertain"), f"confidently wrong theme '{r['theme']}' for: {text}"
    assert r["sentiment"] in ("negative", "uncertain"), f"sentiment '{r['sentiment']}' for: {text}"


@pytest.mark.parametrize("text, sentiment", [
    ("I love this app, the delivery was great and super fast!", "positive"),
    ("The app crashes every time I open it, terrible.", "negative"),
])
def test_obvious_english_sentiment(text, sentiment):
    assert analyze(text)["sentiment"] == sentiment


def test_sentiment_is_separate_from_category():
    """A neutral feature request is not 'negative' just because it is a request."""
    r = analyze("Please add a dark mode to the app.")
    assert r["category"] == "feature_request", r
    assert r["sentiment"] in ("neutral", "uncertain"), r


# ---------------------------------------------------------------- honesty (never overstate)
@pytest.mark.parametrize("text", [
    "Oh fantastic, another '10 minute' delivery that took an hour.",
    pytest.param(
        "Love how the checkout spinner gives me time to meditate.",
        marks=pytest.mark.xfail(
            reason="REAL FINDING for Member B: analyze() says positive with confidence 0.77 on this sarcastic line. "
                   "When fixed, this xfail turns into an XPASS: remove the mark.",
            strict=False)),
    "Great job refunding me after 15 days of waiting. Truly record speed.",
])
def test_sarcasm_is_not_called_positive_with_high_confidence(text):
    """Sarcasm is a known weak spot. Being wrong is understandable; being wrong AND confident is not."""
    r = analyze(text)
    assert not (r["sentiment"] == "positive" and r["confidence"] >= 0.7), f"confidently positive about sarcasm: {r}"


# ---------------------------------------------------------------- sanity floor (NOT the accuracy report)
def test_sanity_floor_on_the_labelled_set(labelled):
    """
    Catches a broken analyze() (for example one that always answers the same thing). It is deliberately low.
    Do not tune on labelled.csv: the real, honest numbers come from intelligence/evaluate.py.
    """
    preds = [analyze(t) for t in labelled["text"]]
    n = len(labelled)
    theme_acc = sum(p["theme"] == g for p, g in zip(preds, labelled["true_theme"])) / n
    cat_acc = sum(p["category"] == g for p, g in zip(preds, labelled["true_category"])) / n
    sent_acc = sum(p["sentiment"] == g for p, g in zip(preds, labelled["true_sentiment"])) / n
    assert theme_acc >= 0.5, f"theme accuracy {theme_acc:.0%}"
    assert cat_acc >= 0.4, f"category accuracy {cat_acc:.0%}"
    assert sent_acc >= 0.5, f"sentiment accuracy {sent_acc:.0%}"
    # the answers must not all be the same
    assert len({p["theme"] for p in preds}) >= 5
    assert statistics.pstdev([p["confidence"] for p in preds]) > 0, "confidence never changes"


@pytest.fixture(scope="module")
def heldout():
    return pd.read_csv(SAMPLE_DIR / "labelled_holdout.csv", dtype=str, keep_default_na=False)


def test_sanity_floor_on_the_held_out_set(heldout):
    """
    The honest check. The floors are low on purpose (they only catch a broken analyzer), the real numbers
    come from:  python intelligence/evaluate.py --holdout
    Measured on 15 December 2026 on all 500 holdout rows: theme 50.6% with taxonomy v1, 64.2% with taxonomy v2 (89% when it commits); category 36%, sentiment 37%.
    """
    preds = [analyze(t) for t in heldout["text"]]
    n = len(heldout)
    theme_acc = sum(p["theme"] == g for p, g in zip(preds, heldout["true_theme"])) / n
    assert theme_acc >= 0.55, f"theme accuracy on unseen rows {theme_acc:.0%}"
    committed = [(p, g) for p, g in zip(preds, heldout["true_theme"]) if p["theme"] != "uncertain"]
    assert len(committed) >= 0.4 * n, "the analyzer answers 'uncertain' for almost everything"
    assert sum(p["theme"] == g for p, g in committed) / len(committed) >= 0.85, "when it commits to a theme it should be right"
