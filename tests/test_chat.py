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


def test_truncated_invalid_json_gives_fallback_with_note(monkeypatch):
    """(a) Truncated or invalid JSON gives mode 'fallback' with a note."""
    monkeypatch.setattr(
        llm_chat,
        "generate",
        lambda system, prompt, max_tokens=2048: '{"answer": "Partial',
    )

    result = llm_chat.answer_question("Mr. Smith", _sample_records(), [], "What did he say?")
    assert result["status"] == "ok"
    assert result["mode"] == "fallback"
    assert result.get("note", "").startswith("Invalid JSON from model")


def test_json_wrapped_in_extra_text_is_parsed(monkeypatch):
    """(b) JSON wrapped in extra prose/text is still parsed."""
    monkeypatch.setattr(
        llm_chat,
        "generate",
        lambda system, prompt, max_tokens=2048: (
            'Here is the JSON response:\n'
            '{"answer": "He complained about late deliveries.", "evidence": [1], "answerable": true}\n'
            'Hope that helps!'
        ),
    )

    result = llm_chat.answer_question("Mr. Smith", _sample_records(), [], "What did he complain about?")
    assert result["status"] == "ok"
    assert result["mode"] == "llm"
    assert result["answer"] == "He complained about late deliveries."
    assert result["evidence"] == [1]


def test_answerable_false_with_empty_evidence_is_accepted(monkeypatch):
    """(c) answerable false with empty evidence is accepted in mode 'llm'."""
    monkeypatch.setattr(
        llm_chat,
        "generate",
        lambda system, prompt, max_tokens=2048: json.dumps(
            {
                "answer": "I can only answer from this customer's feedback, and the records do not contain that.",
                "evidence": [],
                "answerable": False,
            }
        ),
    )

    result = llm_chat.answer_question("Mr. Smith", _sample_records(), [], "What is the capital of France?")
    assert result["status"] == "ok"
    assert result["mode"] == "llm"
    assert result["evidence"] == []
    assert "only answer from this customer's feedback" in result["answer"]


def test_answerable_true_with_no_valid_evidence_is_replaced(monkeypatch):
    """(d) answerable true with no valid evidence is replaced by the safe message."""
    monkeypatch.setattr(
        llm_chat,
        "generate",
        lambda system, prompt, max_tokens=2048: json.dumps(
            {
                "answer": "He wants a mobile app redesign.",
                "evidence": [9999],
                "answerable": True,
            }
        ),
    )

    result = llm_chat.answer_question("Mr. Smith", _sample_records(), [], "What does he want?")
    assert result["status"] == "ok"
    assert result["mode"] == "llm"
    assert result["evidence"] == []
    assert result["answer"] == "I could not find support for that in the records."


def test_llm_unavailable_429_appears_in_note(monkeypatch):
    """(e) LLMUnavailable('HTTP error: 429') appears in the fallback note."""
    def raise_429(system: str, prompt: str, max_tokens: int = 2048) -> str:
        raise LLMUnavailable("HTTP error: 429 Too Many Requests")

    monkeypatch.setattr(llm_chat, "generate", raise_429)

    result = llm_chat.answer_question("Mr. Smith", _sample_records(), [], "What did he complain about?")
    assert result["status"] == "ok"
    assert result["mode"] == "fallback"
    assert "HTTP error: 429" in result.get("note", "")


def test_prompt_contains_theme_category_sentiment_and_excludes_extra_fields(monkeypatch):
    """Prompt sent to generate includes theme, category, sentiment, product_area, and drops extra fields."""
    captured = {}

    def fake_generate(system: str, prompt: str, max_tokens: int = 2048) -> str:
        captured["system"] = system
        captured["prompt"] = prompt
        return json.dumps({"answer": "Theme is delivery_partner.", "evidence": [10], "answerable": True})

    monkeypatch.setattr(llm_chat, "generate", fake_generate)

    records = [
        {
            "feedback_id": 10,
            "text": "Driver arrived late",
            "trust_level": "official",
            "theme": "delivery_partner",
            "category": "complaint",
            "sentiment": "negative",
            "product_area": "logistics",
            "created_at": "2026-01-05T10:00:00+00:00",
            "internal_secret": "should_not_be_sent",
        }
    ]
    result = llm_chat.answer_question("Mr. Smith", records, [], "What theme is this?")
    assert result["status"] == "ok"
    assert "delivery_partner" in captured["prompt"]
    assert "complaint" in captured["prompt"]
    assert "negative" in captured["prompt"]
    assert "logistics" in captured["prompt"]
    assert "internal_secret" not in captured["prompt"]
    assert "should_not_be_sent" not in captured["prompt"]


def test_payment_failure_theme_record_is_cited_in_evidence(monkeypatch):
    """A record with theme 'payment_failure' is cited in the mocked evidence."""
    records = [
        {
            "feedback_id": 42,
            "text": "Card declined twice at checkout",
            "trust_level": "official",
            "theme": "payment_failure",
            "category": "bug",
            "sentiment": "negative",
            "created_at": "2026-01-06T10:00:00+00:00",
        }
    ]

    monkeypatch.setattr(
        llm_chat,
        "generate",
        lambda system, prompt, max_tokens=2048: json.dumps(
            {
                "answer": "There is a payment_failure issue reported at checkout.",
                "evidence": [42],
                "answerable": True,
            }
        ),
    )

    result = llm_chat.answer_question("Mr. Smith", records, [], "Are there payment issues?")
    assert result["status"] == "ok"
    assert result["mode"] == "llm"
    assert result["evidence"] == [42]


def test_general_answer_keeps_empty_evidence_and_type_general(monkeypatch):
    """General answer forces empty evidence and returns answer_type 'general'."""
    monkeypatch.setattr(
        llm_chat,
        "generate",
        lambda system, prompt, max_tokens=2048: json.dumps(
            {
                "answer": "You could use FastAPI, scikit-learn, and BERTopic.",
                "evidence": [1],
                "answer_type": "general",
            }
        ),
    )

    result = llm_chat.answer_question(
        "Mr. Smith",
        _sample_records(),
        [],
        "Name the tech stack I could use to build such themes",
    )
    assert result["status"] == "ok"
    assert result["mode"] == "llm"
    assert result["answer_type"] == "general"
    assert result["evidence"] == []


def test_mixed_without_valid_evidence_becomes_general(monkeypatch):
    """A 'mixed' answer with no valid evidence IDs is downgraded to 'general'."""
    monkeypatch.setattr(
        llm_chat,
        "generate",
        lambda system, prompt, max_tokens=2048: json.dumps(
            {
                "answer": "Consider sending an apology email.",
                "evidence": [9999],
                "answer_type": "mixed",
            }
        ),
    )

    result = llm_chat.answer_question("Mr. Smith", _sample_records(), [], "What should I do?")
    assert result["status"] == "ok"
    assert result["mode"] == "llm"
    assert result["answer_type"] == "general"
    assert result["evidence"] == []


def test_records_answer_with_only_fake_ids_is_replaced(monkeypatch):
    """A 'records' answer with only fake evidence IDs is replaced with the safe message."""
    monkeypatch.setattr(
        llm_chat,
        "generate",
        lambda system, prompt, max_tokens=2048: json.dumps(
            {
                "answer": "He requested a refund yesterday.",
                "evidence": [9999],
                "answer_type": "records",
            }
        ),
    )

    result = llm_chat.answer_question("Mr. Smith", _sample_records(), [], "Did he ask for a refund?")
    assert result["status"] == "ok"
    assert result["mode"] == "llm"
    assert result["answer_type"] == "records"
    assert result["evidence"] == []
    assert result["answer"] == "I could not find support for that in the records."


def test_records_only_scope_blocks_general_answers(monkeypatch):
    """When scope is 'records_only', a 'general' answer is blocked and replaced."""
    monkeypatch.setattr(
        llm_chat,
        "generate",
        lambda system, prompt, max_tokens=2048: json.dumps(
            {
                "answer": "Use Python and FastAPI.",
                "evidence": [],
                "answer_type": "general",
            }
        ),
    )

    result = llm_chat.answer_question(
        "Mr. Smith",
        _sample_records(),
        [],
        "What tech stack should I use?",
        scope="records_only",
    )
    assert result["status"] == "ok"
    assert result["mode"] == "llm"
    assert result["answer_type"] == "records"
    assert result["evidence"] == []
    assert result["answer"] == "I can only answer from this customer's feedback."


def test_insight_with_fake_id_is_sanitised_and_summary_in_prompt(monkeypatch):
    """Insight drops fake evidence IDs and unknown keys, while keeping summary in prompt."""
    captured = {}

    def fake_generate(system: str, prompt: str, max_tokens: int = 2048) -> str:
        captured["prompt"] = prompt
        return json.dumps(
            {
                "answer": "Late delivery is the main issue.",
                "evidence": [1],
                "answer_type": "records",
            }
        )

    monkeypatch.setattr(llm_chat, "generate", fake_generate)

    insight = {
        "summary": "Customer experienced repeated late deliveries.",
        "stated_preferences": [{"point": "Prefers email updates", "evidence": [2, 9999]}],
        "recurring_issues": [{"point": "Late deliveries", "evidence": [1]}],
        "suggested_actions": [],
        "extra_untrusted_field": "ignore me",
    }

    result = llm_chat.answer_question(
        "Mr. Smith",
        _sample_records(),
        [],
        "What is the summary?",
        insight=insight,
    )
    assert result["status"] == "ok"
    prompt = captured["prompt"]
    assert "<insight>" in prompt
    assert "Customer experienced repeated late deliveries." in prompt
    assert "9999" not in prompt
    assert "extra_untrusted_field" not in prompt


def test_oversized_insight_is_truncated(monkeypatch):
    """Oversized insight strings and total payload are truncated before reaching the prompt."""
    captured = {}

    def fake_generate(system: str, prompt: str, max_tokens: int = 2048) -> str:
        captured["prompt"] = prompt
        return json.dumps({"answer": "General advice.", "evidence": [], "answer_type": "general"})

    monkeypatch.setattr(llm_chat, "generate", fake_generate)

    huge_insight = {
        "summary": "S" * 1000,
        "stated_preferences": [
            {"point": f"Pref {i} " + ("A" * 500), "evidence": [1]}
            for i in range(20)
        ],
        "recurring_issues": [
            {"point": f"Issue {i} " + ("B" * 500), "evidence": [2]}
            for i in range(20)
        ],
        "suggested_actions": [
            {"point": f"Action {i} " + ("C" * 500), "evidence": [1]}
            for i in range(20)
        ],
    }

    llm_chat.answer_question("Mr. Smith", _sample_records(), [], "Give advice", insight=huge_insight)
    prompt = captured["prompt"]
    insight_start = prompt.index("<insight>\n") + len("<insight>\n")
    insight_end = prompt.index("\n</insight>")
    insight_json_str = prompt[insight_start:insight_end]
    assert len(insight_json_str) <= 3000
    parsed_insight = json.loads(insight_json_str)
    assert len(parsed_insight["summary"]) <= 300
