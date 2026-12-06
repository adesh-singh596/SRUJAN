from datetime import datetime, timezone
import json

from fastapi.responses import JSONResponse
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base
from backend.main import app
from backend.models import Feedback
from backend.routers import customers as customers_router


def _make_test_session():
    """Create an isolated in-memory SQLite session for testing."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    return TestingSessionLocal()


def _seed_feedback(db, items: list[dict]):
    """Insert sample Feedback rows into the test database."""
    for idx, item in enumerate(items, start=1):
        db.add(
            Feedback(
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
                dedupe_key=f"key-{idx}",
            )
        )
    db.commit()


def test_insights_route_registered():
    """Verify GET /customers/{customer}/insights is registered on the FastAPI app."""
    openapi_paths = app.openapi()["paths"]
    assert "/customers/{customer}/insights" in openapi_paths
    assert "get" in openapi_paths["/customers/{customer}/insights"]


def test_customer_insights_name_matching_and_record_shape(monkeypatch):
    """Variants like Mr.Smith, Mr. Smith, mr smith, MR.SMITH should all match."""
    db = _make_test_session()
    try:
        _seed_feedback(
            db,
            [
                {"customer": "Mr. Smith", "text": "Checkout crashed", "trust_level": "official"},
                {"customer": "mr smith", "text": "Prefers invoice PDF", "trust_level": "employee_reported"},
                {"customer": "MR.SMITH", "text": "Slow search page", "trust_level": "official"},
                {"customer": None, "text": "Anonymous row without customer"},
                {"customer": "Ms. Jones", "text": "Different customer"},
            ],
        )

        captured = {}

        def fake_build_insight(customer: str, records: list[dict]) -> dict:
            captured["customer"] = customer
            captured["records"] = records
            return {
                "status": "ok",
                "mode": "llm",
                "customer": customer,
                "record_count": len(records),
                "summary": "Mock summary",
                "stated_preferences": [],
                "recurring_issues": [],
                "suggested_actions": [],
                "advisory": True,
            }

        monkeypatch.setattr(customers_router, "build_insight", fake_build_insight)

        body = customers_router.get_customer_insights("Mr.Smith", db=db)
        assert body["status"] == "ok"
        assert body["record_count"] == 3
        assert len(captured["records"]) == 3

        expected_keys = {
            "feedback_id",
            "text",
            "trust_level",
            "category",
            "sentiment",
            "theme",
            "created_at",
        }
        for rec in captured["records"]:
            assert set(rec.keys()) == expected_keys
            assert isinstance(rec["created_at"], str)
            datetime.fromisoformat(rec["created_at"])
    finally:
        db.close()


def test_customer_insights_fewer_than_two_records(monkeypatch):
    """0 or 1 matching records should return insufficient_data with mode none."""
    db = _make_test_session()
    try:
        _seed_feedback(
            db,
            [
                {"customer": "Alice", "text": "Only one note"},
            ],
        )
        monkeypatch.setenv("LLM_ENABLED", "false")

        body_zero = customers_router.get_customer_insights("UnknownPerson", db=db)
        assert body_zero["status"] == "insufficient_data"
        assert body_zero["mode"] == "none"
        assert body_zero["record_count"] == 0

        body_one = customers_router.get_customer_insights("Alice", db=db)
        assert body_one["status"] == "insufficient_data"
        assert body_one["mode"] == "none"
        assert body_one["record_count"] == 1
    finally:
        db.close()


def test_customer_insights_unexpected_error_not_500(monkeypatch):
    """An unexpected exception from build_insight should return standard error JSON, not 500."""
    db = _make_test_session()
    try:
        def boom(customer: str, records: list[dict]) -> dict:
            raise RuntimeError("unexpected failure")

        monkeypatch.setattr(customers_router, "build_insight", boom)

        resp = customers_router.get_customer_insights("Mr.Smith", db=db)
        assert isinstance(resp, JSONResponse)
        assert resp.status_code != 500
        data = json.loads(resp.body.decode("utf-8"))
        assert "error" in data
        assert data["details"] == []
    finally:
        db.close()
