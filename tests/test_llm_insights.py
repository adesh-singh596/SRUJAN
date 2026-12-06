import json

from backend.llm import insights
from backend.llm.client import LLMUnavailable


def _sample_records():
    return [
        {
            "feedback_id": 1,
            "text": "Prefers dark mode in the app",
            "trust_level": "official",
            "category": "suggestion",
            "sentiment": "neutral",
            "theme": "app_features",
            "created_at": "2026-01-01T10:00:00+00:00",
        },
        {
            "feedback_id": 2,
            "text": "Delivery arrived late twice",
            "trust_level": "Employee-reported",
            "category": "complaint",
            "sentiment": "negative",
            "theme": "delivery_partner",
            "created_at": "2026-01-02T10:00:00+00:00",
        },
    ]


def test_fewer_than_two_records_skips_llm(monkeypatch):
    """(a) Fewer than 2 records returns insufficient_data without calling generate."""
    called = False

    def fake_generate(system: str, prompt: str, max_tokens: int = 900) -> str:
        nonlocal called
        called = True
        return "{}"

    monkeypatch.setattr(insights, "generate", fake_generate)

    result = insights.build_insight("Mr. Smith", [_sample_records()[0]])
    assert result["status"] == "insufficient_data"
    assert result["mode"] == "none"
    assert called is False


def test_valid_mocked_json_reply_returns_llm_mode(monkeypatch):
    """(b) A valid mocked JSON reply returns mode 'llm' and parsed insights."""
    mock_payload = {
        "summary": "Customer wants dark mode and reported late deliveries.",
        "stated_preferences": [{"point": "Prefers dark mode", "evidence": [1]}],
        "recurring_issues": [{"point": "Late deliveries", "evidence": [2]}],
        "suggested_actions": [{"point": "Follow up on delivery SLA", "evidence": [2]}],
    }

    monkeypatch.setattr(
        insights,
        "generate",
        lambda system, prompt, max_tokens=900: json.dumps(mock_payload),
    )

    result = insights.build_insight("Mr. Smith", _sample_records())
    assert result["status"] == "ok"
    assert result["mode"] == "llm"
    assert result["summary"] == mock_payload["summary"]
    assert len(result["stated_preferences"]) == 1
    assert len(result["recurring_issues"]) == 1
    assert len(result["suggested_actions"]) == 1
    assert result["rejected_points"] == 0


def test_fake_evidence_id_is_dropped_and_counted(monkeypatch):
    """(c) A point with only fake evidence IDs is dropped and counted in rejected_points."""
    mock_payload = {
        "summary": "Summary text.",
        "stated_preferences": [
            {"point": "Valid preference", "evidence": [1]},
            {"point": "Hallucinated preference", "evidence": [999]},
        ],
        "recurring_issues": [
            {"point": "Hallucinated issue", "evidence": [888]},
        ],
        "suggested_actions": [],
    }

    monkeypatch.setattr(
        insights,
        "generate",
        lambda system, prompt, max_tokens=900: json.dumps(mock_payload),
    )

    result = insights.build_insight("Mr. Smith", _sample_records())
    assert result["mode"] == "llm"
    assert result["rejected_points"] == 2
    assert result["stated_preferences"] == [{"point": "Valid preference", "evidence": [1]}]
    assert result["recurring_issues"] == []


def test_llm_unavailable_returns_fallback_mode(monkeypatch):
    """(d) When generate raises LLMUnavailable, return status 'ok' and mode 'fallback'."""
    def raise_unavailable(system: str, prompt: str, max_tokens: int = 900) -> str:
        raise LLMUnavailable("API key missing")

    monkeypatch.setattr(insights, "generate", raise_unavailable)

    result = insights.build_insight("Mr. Smith", _sample_records())
    assert result["status"] == "ok"
    assert result["mode"] == "fallback"
    assert "note" in result
    assert result["record_count"] == 2


def test_employee_reported_trust_level_normalization(monkeypatch):
    """(e) trust_level 'Employee-reported' is normalized and counted as employee_reported."""
    monkeypatch.setattr(
        insights,
        "generate",
        lambda system, prompt, max_tokens=900: json.dumps(
            {
                "summary": "Summary.",
                "stated_preferences": [],
                "recurring_issues": [],
                "suggested_actions": [],
            }
        ),
    )

    result = insights.build_insight("Mr. Smith", _sample_records())
    assert result["official_count"] == 1
    assert result["employee_reported_count"] == 1

