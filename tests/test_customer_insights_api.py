from datetime import datetime, timezone
import json

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base
from backend.llm import insights as llm_insights
from backend.main import app
from backend.models import Feedback
from backend.routers import customers as customers_router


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
            category=item.get("category", "bug"),
            sentiment=item.get("sentiment", "negative"),
            confidence=0.9,
            theme=item.get("theme", "checkout"),
            analysis_version="v1",
            dedupe_key=f"api-key-{idx}",
        )
        db.add(row)
        rows.append(row)
    db.commit()
    for row in rows:
        db.refresh(row)
    return [row.feedback_id for row in rows]


def test_customer_routes_registered():
    """Both /customers and /customers/{customer}/insights are registered on the app."""
    paths = app.openapi()["paths"]
    assert "/customers" in paths
    assert "get" in paths["/customers"]
    assert "/customers/{customer}/insights" in paths
    assert "get" in paths["/customers/{customer}/insights"]


def test_mr_smith_variants_return_same_record_ids(monkeypatch):
    """(a) 'Mr.Smith' and 'Mr. Smith' return the exact same record_ids."""
    db = _make_test_session()
    try:
        _seed_feedback(
            db,
            [
                {"customer": "Mr. Smith", "text": "Checkout crashed"},
                {"customer": "Mr.Smith", "text": "Invoice PDF missing"},
                {"customer": "Other Person", "text": "Unrelated"},
            ],
        )

        monkeypatch.setattr(
            llm_insights,
            "generate",
            lambda system, prompt, max_tokens=900: json.dumps(
                {
                    "summary": "Checkout and invoice issues.",
                    "stated_preferences": [],
                    "recurring_issues": [],
                    "suggested_actions": [],
                }
            ),
        )

        res1 = customers_router.get_customer_insights("Mr.Smith", db=db)
        res2 = customers_router.get_customer_insights("Mr. Smith", db=db)

        assert res1["record_ids"] == res2["record_ids"]
        assert len(res1["record_ids"]) == 2
    finally:
        db.close()


def test_single_record_customer_returns_insufficient_data():
    """(b) A customer with 1 record returns status 'insufficient_data'."""
    db = _make_test_session()
    try:
        _seed_feedback(db, [{"customer": "SingleUser", "text": "Only one feedback"}])
        res = customers_router.get_customer_insights("SingleUser", db=db)
        assert res["status"] == "insufficient_data"
        assert res["mode"] == "none"
        assert res["record_count"] == 1
    finally:
        db.close()


def test_unknown_customer_returns_insufficient_data_without_error():
    """(c) Unknown customer returns a 200-ready dict (not 404 or 500)."""
    db = _make_test_session()
    try:
        res = customers_router.get_customer_insights("DoesNotExist", db=db)
        assert isinstance(res, dict)
        assert res["status"] == "insufficient_data"
        assert res["mode"] == "none"
        assert res["record_count"] == 0
    finally:
        db.close()


def test_list_customers_groups_variants_and_sorts_descending():
    """(d) GET /customers lists Mr. Smith once even with multiple spellings."""
    db = _make_test_session()
    try:
        _seed_feedback(
            db,
            [
                {"customer": "Mr. Smith", "text": "One"},
                {"customer": "Mr. Smith", "text": "Two"},
                {"customer": "Mr.Smith", "text": "Three"},
                {"customer": "Alice", "text": "Four"},
                {"customer": None, "text": "Null customer"},
            ],
        )

        items = customers_router.list_customers(db=db)
        assert len(items) == 2
        assert items[0] == {"customer": "Mr. Smith", "record_count": 3}
        assert items[1] == {"customer": "Alice", "record_count": 1}
    finally:
        db.close()


def test_every_evidence_id_exists_in_database(monkeypatch):
    """(e) Every evidence ID in a mocked successful reply exists in the database."""
    db = _make_test_session()
    try:
        ids = _seed_feedback(
            db,
            [
                {"customer": "Mr. Smith", "text": "Prefers email updates"},
                {"customer": "mr smith", "text": "App freezes on export"},
            ],
        )
        valid_db_ids = set(ids)

        monkeypatch.setattr(
            llm_insights,
            "generate",
            lambda system, prompt, max_tokens=900: json.dumps(
                {
                    "summary": "Prefers email updates and saw export freeze.",
                    "stated_preferences": [
                        {"point": "Prefers email updates", "evidence": [ids[0]]},
                        {"point": "Fake preference", "evidence": [999999]},
                    ],
                    "recurring_issues": [
                        {"point": "App freezes on export", "evidence": [ids[1]]},
                    ],
                    "suggested_actions": [
                        {"point": "Investigate export freeze", "evidence": [ids[1]]},
                    ],
                }
            ),
        )

        res = customers_router.get_customer_insights("Mr.Smith", db=db)
        assert res["status"] == "ok"
        assert res["mode"] == "llm"
        assert res["rejected_points"] == 1

        for section in ("stated_preferences", "recurring_issues", "suggested_actions"):
            for point in res[section]:
                assert point["evidence"]
                for eid in point["evidence"]:
                    assert eid in valid_db_ids
    finally:
        db.close()

