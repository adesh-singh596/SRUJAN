from datetime import datetime, timezone
import json

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base
from backend.llm import chat as llm_chat
from backend.llm.client import LLMUnavailable
from backend.main import app
from backend.models import Feedback
from backend.routers import customers as customers_router


def _sample_records() -> list[dict]:
    return [
        {
            "feedback_id": 1,
            "text": "Delivery was late twice this week",
            "trust_level": "official",
            "category": "complaint",
            "sentiment": "negative",
            "theme": "delivery_partner",
            "created_at": "2026-01-01T10:00:00+00:00",
        },
        {
            "feedback_id": 2,
            "text": "Prefers email updates over phone calls",
            "trust_level": "employee_reported",
            "category": "suggestion",
            "sentiment": "neutral",
            "theme": "communication",
            "created_at": "2026-01-02T10:00:00+00:00",
        },
    ]


def _make_test_session():
    """Create an isolated in-memory SQLite session for API tests."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    return TestingSessionLocal()


def _seed_feedback(db, items: list[dict]) -> list[int]:
    """Insert Feedback rows and return their generated feedback_ids."""
    rows = []
    for idx, item in enumerate(items, start=1):
        row = Feedback(
            source="csv",
            trust_level=item.get("trust_level", "official"),
            created_at=datetime(2026, 1, idx, 12, 0, tzinfo=timezone.utc),
            text=item["text"],
            customer=item.get("customer"),
            category=item.get("category", "complaint"),
            sentiment=item.get("sentiment", "negative"),
            confidence=0.9,
            theme=item.get("theme", "delivery_partner"),
            analysis_version="v1",
            dedupe_key=f"chat-test-key-{idx}",
        )
        db.add(row)
        rows.append(row)
    db.commit()
    for row in rows:
        db.refresh(row)
    return [row.feedback_id for row in rows]


def test_empty_question_returns_invalid_without_calling_generate(monkeypatch):
    """(a) Empty question returns status 'invalid' and never calls generate."""
    called = False

    def fake_generate(system: str, prompt: str, max_tokens: int = 512) -> str:
        nonlocal called
        called = True
        return "{}"

    monkeypatch.setattr(llm_chat, "generate", fake_generate)

    result = llm_chat.answer_question("Mr. Smith", _sample_records(), [], "   ")
    assert result["status"] == "invalid"
    assert result["mode"] == "none"
    assert called is False


def test_valid_mocked_reply_returns_llm_mode_with_evidence(monkeypatch):
    """(b) A valid mocked reply returns mode 'llm' with valid evidence."""
    monkeypatch.setattr(
        llm_chat,
        "generate",
        lambda system, prompt, max_tokens=512: json.dumps(
            {
                "answer": "He complained about late deliveries.",
                "evidence": [1],
            }
        ),
    )

    result = llm_chat.answer_question("Mr. Smith", _sample_records(), [], "What did he complain about?")
    assert result["status"] == "ok"
    assert result["mode"] == "llm"
    assert result["answer"] == "He complained about late deliveries."
    assert result["evidence"] == [1]


def test_fake_evidence_id_is_removed(monkeypatch):
    """(c) A fake evidence ID is removed from evidence."""
    monkeypatch.setattr(
        llm_chat,
        "generate",
        lambda system, prompt, max_tokens=512: json.dumps(
            {
                "answer": "He complained about late deliveries.",
                "evidence": [1, 9999],
            }
        ),
    )

    result = llm_chat.answer_question("Mr. Smith", _sample_records(), [], "What did he complain about?")
    assert result["status"] == "ok"
    assert result["mode"] == "llm"
    assert result["evidence"] == [1]


def test_answer_with_no_valid_evidence_is_replaced(monkeypatch):
    """(d) An answer with no valid evidence is replaced by the safe message."""
    monkeypatch.setattr(
        llm_chat,
        "generate",
        lambda system, prompt, max_tokens=512: json.dumps(
            {
                "answer": "He lives in Mumbai and prefers phone calls.",
                "evidence": [9999],
            }
        ),
    )

    result = llm_chat.answer_question("Mr. Smith", _sample_records(), [], "Where does he live?")
    assert result["status"] == "ok"
    assert result["mode"] == "llm"
    assert result["evidence"] == []
    assert result["answer"] == "I could not find support for that in the records."


def test_llm_unavailable_returns_fallback_mode(monkeypatch):
    """(e) LLMUnavailable gives mode 'fallback', not an exception."""
    def raise_unavailable(system: str, prompt: str, max_tokens: int = 512) -> str:
        raise LLMUnavailable("API key missing")

    monkeypatch.setattr(llm_chat, "generate", raise_unavailable)

    result = llm_chat.answer_question("Mr. Smith", _sample_records(), [], "What did he complain about?")
    assert result["status"] == "ok"
    assert result["mode"] == "fallback"
    assert result["evidence"] == []
    assert "AI is unavailable right now" in result["answer"]


def test_history_trimmed_to_6_and_question_truncated_to_500(monkeypatch):
    """(f) History longer than 6 is trimmed, and a question over 500 chars is truncated."""
    captured = {}

    def fake_generate(system: str, prompt: str, max_tokens: int = 512) -> str:
        captured["prompt"] = prompt
        return json.dumps({"answer": "Late deliveries.", "evidence": [1]})

    monkeypatch.setattr(llm_chat, "generate", fake_generate)

    long_history = [
        {"role": "user" if i % 2 == 0 else "assistant", "content": f"msg-{i}"}
        for i in range(10)
    ]
    long_question = "x" * 600

    result = llm_chat.answer_question("Mr. Smith", _sample_records(), long_history, long_question)
    assert result["status"] == "ok"

    prompt = captured["prompt"]
    # Only the last 6 messages (msg-4 .. msg-9) should be in the prompt.
    assert "msg-0" not in prompt
    assert "msg-3" not in prompt
    assert "msg-4" in prompt
    assert "msg-9" in prompt

    question_part = prompt.split("Question: ", 1)[1]
    assert len(question_part) == 500


def test_chat_endpoint_customer_name_variants_reach_same_record_ids(monkeypatch):
    """(g) POST /customers/Mr.Smith/chat and POST /customers/Mr. Smith/chat reach the same record_ids."""
    paths = app.openapi()["paths"]
    assert "/customers/{customer}/chat" in paths
    assert "post" in paths["/customers/{customer}/chat"]

    db = _make_test_session()
    try:
        _seed_feedback(
            db,
            [
                {"customer": "Mr. Smith", "text": "Delivery was late"},
                {"customer": "Mr.Smith", "text": "Invoice PDF missing"},
                {"customer": "Other Person", "text": "Unrelated"},
            ],
        )

        monkeypatch.setattr(
            llm_chat,
            "generate",
            lambda system, prompt, max_tokens=512: json.dumps(
                {
                    "answer": "I cannot find that in the records.",
                    "evidence": [],
                }
            ),
        )

        req = customers_router.ChatRequest(
            question="What did he complain about?",
            history=[],
        )
        data1 = customers_router.chat_with_customer("Mr.Smith", body=req, db=db)
        data2 = customers_router.chat_with_customer("Mr. Smith", body=req, db=db)

        assert data1["record_ids"] == data2["record_ids"]
        assert len(data1["record_ids"]) == 2
    finally:
        db.close()
