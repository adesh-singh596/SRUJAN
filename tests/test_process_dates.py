from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base
from backend.models import Feedback
from backend.pipeline.process import parse_created_at, process_csv_row

EXPECTED_ERROR = "date not recognised (use YYYY-MM-DD or DD/MM/YYYY)"
DEFAULT_DT = datetime(2026, 1, 1, 9, 0, tzinfo=timezone.utc)


def _make_test_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    return TestingSessionLocal()


def test_parse_created_at_day_first_slash():
    assert parse_created_at("03/04/2026", DEFAULT_DT) == datetime(2026, 4, 3, 0, 0, tzinfo=timezone.utc)
    assert parse_created_at("13/04/2026", DEFAULT_DT) == datetime(2026, 4, 13, 0, 0, tzinfo=timezone.utc)


def test_parse_created_at_day_first_dash_and_dot():
    assert parse_created_at("03-04-2026", DEFAULT_DT) == datetime(2026, 4, 3, 0, 0, tzinfo=timezone.utc)
    assert parse_created_at("03.04.2026", DEFAULT_DT) == datetime(2026, 4, 3, 0, 0, tzinfo=timezone.utc)


def test_parse_created_at_iso_date_and_datetime():
    assert parse_created_at("2026-04-03", DEFAULT_DT) == datetime(2026, 4, 3, 0, 0, tzinfo=timezone.utc)
    assert parse_created_at("2026-04-03T10:30:00Z", DEFAULT_DT) == datetime(
        2026, 4, 3, 10, 30, tzinfo=timezone.utc
    )


def test_parse_created_at_blank_returns_default():
    assert parse_created_at("", DEFAULT_DT) == DEFAULT_DT
    assert parse_created_at("   ", DEFAULT_DT) == DEFAULT_DT


@pytest.mark.parametrize("bad_value", ["04/13/2026", "not-a-date", "yesterday"])
def test_parse_created_at_invalid_dates_raise_expected_reason(bad_value):
    with pytest.raises(ValueError) as exc_info:
        parse_created_at(bad_value, DEFAULT_DT)
    assert str(exc_info.value) == EXPECTED_ERROR


def test_process_csv_row_dates_dedupe_and_failures():
    db = _make_test_session()
    try:
        rows = [
            {"text": "First valid slash date", "created_at": "03/04/2026"},
            {"text": "Second valid slash date", "created_at": "13/04/2026"},
            {"text": "Third valid iso date", "created_at": "2026-04-03"},
            {"text": "First valid slash date", "created_at": "2026-04-03"},
            {"text": "Empty date defaults to now", "created_at": ""},
            {"text": "Month 13 should fail", "created_at": "04/13/2026"},
            {"text": "Relative word should fail", "created_at": "yesterday"},
        ]

        saved = 0
        duplicates = 0
        failed = 0
        errors = []
        for idx, row in enumerate(rows, start=2):
            try:
                _, is_dup = process_csv_row(db=db, row=row, import_time=DEFAULT_DT, commit=True)
                if is_dup:
                    duplicates += 1
                else:
                    saved += 1
            except Exception as exc:
                db.rollback()
                failed += 1
                errors.append({"row": idx, "reason": str(exc)})

        assert saved == 4
        assert duplicates == 1
        assert failed == 2
        assert errors == [
            {"row": 7, "reason": EXPECTED_ERROR},
            {"row": 8, "reason": EXPECTED_ERROR},
        ]

        stored = db.query(Feedback).order_by(Feedback.feedback_id).all()
        assert len(stored) == 4
        assert stored[0].created_at.replace(tzinfo=None) == datetime(2026, 4, 3, 0, 0)
        assert stored[1].created_at.replace(tzinfo=None) == datetime(2026, 4, 13, 0, 0)
        assert stored[2].created_at.replace(tzinfo=None) == datetime(2026, 4, 3, 0, 0)
        assert stored[3].created_at.replace(tzinfo=None) == DEFAULT_DT.replace(tzinfo=None)
    finally:
        db.close()
