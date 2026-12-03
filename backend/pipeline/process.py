from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

if __package__ and __package__.startswith("backend."):
    from ..models import Feedback
    from .analyze_stub import run_analysis
    from .dedupe import make_dedupe_key
else:
    from models import Feedback
    from pipeline.analyze_stub import run_analysis
    from pipeline.dedupe import make_dedupe_key


def _clean_optional(value: str | None) -> str | None:
    """Trim whitespace from optional strings and turn blanks into None."""
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned if cleaned else None


def _to_utc(dt: datetime) -> datetime:
    """Ensure a datetime is timezone-aware in UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def process_and_save_feedback(
    db: Session,
    text: str,
    source: str,
    trust_level: str,
    created_at: datetime,
    source_record_id: str | None = None,
    reporter_id: str | None = None,
    product_area: str | None = None,
    customer: str | None = None,
) -> tuple[Feedback | None, bool]:
    """Shared pipeline: clean, dedupe check, analyze(), and save one Feedback row.

    Returns (saved_record, is_duplicate).
    Raises ValueError if text is empty after trimming.
    """
    clean_text = text.strip()
    if not clean_text:
        raise ValueError("text is empty")

    clean_source = source.strip()
    clean_record_id = _clean_optional(source_record_id)
    clean_reporter_id = _clean_optional(reporter_id)
    clean_product_area = _clean_optional(product_area)
    clean_customer = _clean_optional(customer)
    utc_created_at = _to_utc(created_at)

    # Compute the dedupe key and check if this record already exists.
    dedupe_key = make_dedupe_key(
        text=clean_text,
        created_at=utc_created_at,
        source=clean_source,
        source_record_id=clean_record_id,
    )
    existing = (
        db.query(Feedback.feedback_id)
        .filter(Feedback.dedupe_key == dedupe_key)
        .first()
    )
    if existing is not None:
        return None, True

    # Classify text via intelligence/analyze.py (or temporary stub).
    analysis, analysis_version = run_analysis(clean_text)

    record = Feedback(
        source=clean_source,
        trust_level=trust_level,
        source_record_id=clean_record_id,
        reporter_id=clean_reporter_id,
        created_at=utc_created_at,
        text=clean_text,
        product_area=clean_product_area,
        customer=clean_customer,
        category=analysis["category"],
        sentiment=analysis["sentiment"],
        confidence=analysis["confidence"],
        theme=analysis["theme"],
        analysis_version=analysis_version,
        dedupe_key=dedupe_key,
    )

    db.add(record)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return None, True

    db.refresh(record)
    return record, False

