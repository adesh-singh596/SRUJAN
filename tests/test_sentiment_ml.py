from pathlib import Path
import time

import joblib
import numpy as np

from intelligence import analyze as analyze_mod
from intelligence import sentiment as sentiment_mod
from intelligence.train_sentiment import (
    DEFAULT_MODEL_PATH,
    VALID_CLASSES,
    build_sentiment_pipeline,
    load_and_clean_dataset,
)


def test_model_artifact_loads():
    """Saved joblib artifact exists and loads a Pipeline with tfidf and clf steps."""
    assert Path(DEFAULT_MODEL_PATH).exists()
    model = joblib.load(DEFAULT_MODEL_PATH)
    assert "tfidf" in model.named_steps
    assert "clf" in model.named_steps


def test_prediction_returns_expected_label():
    """Single prediction returns one of positive, negative, or neutral."""
    model = joblib.load(DEFAULT_MODEL_PATH)
    pred = model.predict(["Delivery was very late and food arrived cold"])[0]
    assert pred in VALID_CLASSES


def test_prediction_probabilities_valid_and_sum_to_one():
    """Predicted class probabilities are in [0, 1] and sum approximately to 1."""
    model = joblib.load(DEFAULT_MODEL_PATH)
    probs = model.predict_proba(["Great service and super fast delivery"])[0]
    assert len(probs) == len(VALID_CLASSES)
    assert np.all(probs >= 0.0)
    assert np.all(probs <= 1.0)
    assert np.isclose(np.sum(probs), 1.0, atol=1e-6)


def test_empty_input_handled_safely():
    """Empty string input returns a valid label and probabilities without raising."""
    model = joblib.load(DEFAULT_MODEL_PATH)
    pred = model.predict([""])[0]
    probs = model.predict_proba([""])[0]
    assert pred in VALID_CLASSES
    assert np.isclose(np.sum(probs), 1.0, atol=1e-6)


def test_multiple_predictions_supported():
    """Batch prediction returns one valid label per input text."""
    model = joblib.load(DEFAULT_MODEL_PATH)
    texts = [
        "App crashes every time I open checkout",
        "How do I update my phone number?",
        "Delicious food and polite delivery partner",
    ]
    preds = model.predict(texts)
    assert len(preds) == 3
    assert all(label in VALID_CLASSES for label in preds)


def test_pipeline_deterministic_with_fixed_seed():
    """Training two pipelines with the same fixed random seed yields identical outputs."""
    df, _ = load_and_clean_dataset()
    p1 = build_sentiment_pipeline(random_state=42)
    p2 = build_sentiment_pipeline(random_state=42)

    p1.fit(df["text"], df["true_sentiment"])
    p2.fit(df["text"], df["true_sentiment"])

    samples = [
        "Order never arrived",
        "Please share invoice copy",
        "Fresh and hot meal",
    ]
    assert list(p1.predict(samples)) == list(p2.predict(samples))
    assert np.allclose(p1.predict_proba(samples), p2.predict_proba(samples))


class _FakeModel:
    """Minimal mock model for isolated get_sentiment() tests."""

    def __init__(self, classes: list[str], probs: list[float], exc: Exception | None = None):
        self.classes_ = np.array(classes)
        self._probs = np.array([probs], dtype=float)
        self._exc = exc

    def predict_proba(self, texts: list[str]) -> np.ndarray:
        if self._exc is not None:
            raise self._exc
        return self._probs


def _reset_ml_cache(monkeypatch) -> None:
    """Reset module-level ML cache state so tests remain order-independent."""
    monkeypatch.setattr(sentiment_mod, "_ML_MODEL", None)
    monkeypatch.setattr(sentiment_mod, "_ML_MODEL_LOADED", False)


def test_get_sentiment_uses_ml_model_for_eligible_text(monkeypatch):
    """get_sentiment uses the ML TF-IDF+LR model for eligible English feedback."""
    _reset_ml_cache(monkeypatch)
    fake = _FakeModel(["negative", "neutral", "positive"], [0.85, 0.10, 0.05])
    monkeypatch.setattr(sentiment_mod, "_get_ml_model", lambda: fake)
    label, reason = sentiment_mod.get_sentiment("Delivery was very late and food arrived cold")
    assert label == "negative"
    assert reason.startswith("ML TF-IDF+LR")


def test_get_sentiment_ml_positive_prediction(monkeypatch):
    """1. Confident positive ML prediction returns 'positive'."""
    _reset_ml_cache(monkeypatch)
    fake = _FakeModel(["negative", "neutral", "positive"], [0.05, 0.10, 0.85])
    monkeypatch.setattr(sentiment_mod, "_get_ml_model", lambda: fake)
    label, reason = sentiment_mod.get_sentiment("Great service and super fast delivery")
    assert label == "positive"
    assert reason.startswith("ML TF-IDF+LR")


def test_get_sentiment_ml_neutral_prediction(monkeypatch):
    """2. Confident neutral ML prediction returns 'neutral'."""
    _reset_ml_cache(monkeypatch)
    fake = _FakeModel(["negative", "neutral", "positive"], [0.10, 0.80, 0.10])
    monkeypatch.setattr(sentiment_mod, "_get_ml_model", lambda: fake)
    label, reason = sentiment_mod.get_sentiment("Please share the invoice for my order")
    assert label == "neutral"
    assert reason.startswith("ML TF-IDF+LR")


def test_get_sentiment_low_confidence_triggers_vader(monkeypatch):
    """3. Prediction below 0.55 falls back to VADER."""
    _reset_ml_cache(monkeypatch)
    fake = _FakeModel(["negative", "neutral", "positive"], [0.40, 0.35, 0.25])
    monkeypatch.setattr(sentiment_mod, "_get_ml_model", lambda: fake)
    label, reason = sentiment_mod.get_sentiment("Delicious food and wonderful packaging")
    assert label == "positive"
    assert "VADER" in reason


def test_get_sentiment_missing_model_file_triggers_vader(monkeypatch, tmp_path):
    """4. Missing model artifact falls back safely to VADER."""
    _reset_ml_cache(monkeypatch)
    monkeypatch.setattr(sentiment_mod, "_MODEL_PATH", tmp_path / "does_not_exist.joblib")
    label, reason = sentiment_mod.get_sentiment("Delivery was very late and horrible")
    assert label == "negative"
    assert "VADER" in reason


def test_get_sentiment_corrupted_model_triggers_vader(monkeypatch, tmp_path):
    """5. Corrupted model file raising on joblib.load falls back safely to VADER."""
    _reset_ml_cache(monkeypatch)
    bad_file = tmp_path / "corrupt.joblib"
    bad_file.write_text("not a joblib file", encoding="utf-8")
    monkeypatch.setattr(sentiment_mod, "_MODEL_PATH", bad_file)
    monkeypatch.setattr(sentiment_mod.joblib, "load", lambda path: (_ for _ in ()).throw(ValueError("corrupt")))
    label, reason = sentiment_mod.get_sentiment("Delicious food and wonderful packaging")
    assert label == "positive"
    assert "VADER" in reason


def test_get_sentiment_inference_exception_triggers_vader(monkeypatch):
    """6. Exception inside predict_proba falls back safely to VADER."""
    _reset_ml_cache(monkeypatch)
    fake = _FakeModel(["negative", "neutral", "positive"], [0.9, 0.05, 0.05], exc=RuntimeError("boom"))
    monkeypatch.setattr(sentiment_mod, "_get_ml_model", lambda: fake)
    label, reason = sentiment_mod.get_sentiment("Delivery was very late and horrible")
    assert label == "negative"
    assert "VADER" in reason


def test_get_sentiment_invalid_label_triggers_vader(monkeypatch):
    """7. Unsupported predicted label triggers VADER fallback."""
    _reset_ml_cache(monkeypatch)
    fake = _FakeModel(["negative", "unknown_label", "positive"], [0.05, 0.90, 0.05])
    monkeypatch.setattr(sentiment_mod, "_get_ml_model", lambda: fake)
    label, reason = sentiment_mod.get_sentiment("Delicious food and wonderful packaging")
    assert label == "positive"
    assert "VADER" in reason


def test_get_sentiment_caches_loaded_model(monkeypatch, tmp_path):
    """8. Repeated get_sentiment() calls load the model artifact only once."""
    _reset_ml_cache(monkeypatch)
    model_file = tmp_path / "cached.joblib"
    model_file.write_text("placeholder", encoding="utf-8")
    monkeypatch.setattr(sentiment_mod, "_MODEL_PATH", model_file)

    load_calls = 0
    fake = _FakeModel(["negative", "neutral", "positive"], [0.85, 0.10, 0.05])

    def fake_load(path):
        nonlocal load_calls
        load_calls += 1
        return fake

    monkeypatch.setattr(sentiment_mod.joblib, "load", fake_load)

    sentiment_mod.get_sentiment("Delivery was very late and horrible")
    sentiment_mod.get_sentiment("App crashed again at checkout")
    assert load_calls == 1


def test_get_sentiment_preserves_guard_rules():
    """Existing guard rules still return 'uncertain' before ML inference."""
    for text in (
        "",
        "too short",
        "app bahut slow hai",
        "yeah right, great service",
        "खाना बहुत ठंडा था",
    ):
        label, _ = sentiment_mod.get_sentiment(text)
        assert label == "uncertain"


def test_get_sentiment_falls_back_to_vader_when_model_unavailable(monkeypatch):
    """When the ML model is unavailable, get_sentiment falls back to VADER."""
    _reset_ml_cache(monkeypatch)
    monkeypatch.setattr(sentiment_mod, "_get_ml_model", lambda: None)
    label, reason = sentiment_mod.get_sentiment("Delivery was very late and horrible")
    assert label == "negative"
    assert "VADER" in reason


def test_analyze_contract_and_latency_preserved():
    """analyze() returns the 4 Contract 2 keys in under 200 ms."""
    # Warm up module-level model once, then measure per-record latency.
    analyze_mod.analyze("Warm up text for model")
    start = time.perf_counter()
    res = analyze_mod.analyze("Delicious food and super fast delivery")
    elapsed_ms = (time.perf_counter() - start) * 1000
    assert set(res.keys()) == {"category", "sentiment", "confidence", "theme"}
    assert res["sentiment"] in {"positive", "negative", "neutral", "uncertain"}
    assert elapsed_ms < 200.0
