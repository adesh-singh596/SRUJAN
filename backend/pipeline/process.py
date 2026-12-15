from datetime import datetime, timezone
import logging
import math
from pathlib import Path
import re
import sys

from dateutil import parser as date_parser
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

if __package__ and __package__.startswith("backend."):
    from ..models import Feedback
    from .dedupe import make_dedupe_key
else:
    from models import Feedback
    from pipeline.dedupe import make_dedupe_key

# Ensure the project root is on sys.path so intelligence.analyze can be imported
# even when uvicorn is started from inside backend/.
_PROJECT_ROOT = str(Path(__file__).resolve().parent.parent.parent)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from intelligence.analyze import analyze  # noqa: E402

logger = logging.getLogger(__name__)

# Single source of truth for the analysis version stored in the database.
ANALYSIS_VERSION = "rules-v1"

ALLOWED_CATEGORIES = {
    "bug",
    "feature_request",
    "complaint",
    "suggestion",
    "praise",
    "question",
    "uncertain",
}

ALLOWED_SENTIMENTS = {
    "positive",
    "neutral",
    "negative",
    "uncertain",
}

ALLOWED_TRUST_LEVELS = {
    "official",
    "employee_reported",
}

_FALLBACK_ANALYSIS = {
    "category": "uncertain",
    "sentiment": "uncertain",
    "confidence": 0.0,
    "theme": "uncertain",
}


def _safe_analyze(text: str) -> dict:
    """Call intelligence.analyze.analyze() safely with Contract 1 validation.

    On any error, missing key, or invalid value, logs a warning and returns
    the 'uncertain' fallback so one bad analysis never crashes an import.
    """
    try:
        raw = analyze(text)
    except Exception as exc:
        logger.warning("analyze() raised an error; using fallback: %s", exc)
        return dict(_FALLBACK_ANALYSIS)

    if not isinstance(raw, dict):
        logger.warning("analyze() returned non-dict (%s); using fallback", type(raw).__name__)
        return dict(_FALLBACK_ANALYSIS)

    category = raw.get("category")
    sentiment = raw.get("sentiment")
    theme = raw.get("theme")
    raw_confidence = raw.get("confidence")

    if category not in ALLOWED_CATEGORIES:
        logger.warning("analyze() returned invalid category %r; using fallback", category)
        return dict(_FALLBACK_ANALYSIS)

    if sentiment not in ALLOWED_SENTIMENTS:
        logger.warning("analyze() returned invalid sentiment %r; using fallback", sentiment)
        return dict(_FALLBACK_ANALYSIS)

    if not isinstance(theme, str) or not theme.strip():
        logger.warning("analyze() returned invalid theme %r; using fallback", theme)
        return dict(_FALLBACK_ANALYSIS)

    if isinstance(raw_confidence, bool) or raw_confidence is None:
        logger.warning("analyze() returned invalid confidence %r; using fallback", raw_confidence)
        return dict(_FALLBACK_ANALYSIS)

    try:
        confidence = float(raw_confidence)
    except (TypeError, ValueError):
        logger.warning("analyze() returned non-numeric confidence %r; using fallback", raw_confidence)
        return dict(_FALLBACK_ANALYSIS)

    if not math.isfinite(confidence):
        logger.warning("analyze() returned non-finite confidence %r; using fallback", raw_confidence)
        return dict(_FALLBACK_ANALYSIS)

    # Clamp confidence to [0.0, 1.0].
    clamped_confidence = max(0.0, min(1.0, confidence))

    return {
        "category": category,
        "sentiment": sentiment,
        "confidence": clamped_confidence,
        "theme": theme.strip(),
    }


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


_DATE_PARSE_ERROR = "date not recognised (use YYYY-MM-DD or DD/MM/YYYY)"
_ISO_PREFIX_RE = re.compile(r"^\d{4}-\d{2}-\d{2}(?:$|[T ])")
_DMY_DATE_RE = re.compile(r"^(\d{1,2})([/\-.])(\d{1,2})\2(\d{4})$")


def parse_created_at(raw_value: str, default_dt: datetime) -> datetime:
    """Parse ISO YYYY-MM-DD/datetime or day-first D/M/YYYY into UTC datetime."""
    cleaned = raw_value.strip()
    if not cleaned:
        return default_dt

    if _ISO_PREFIX_RE.match(cleaned):
        try:
            parsed = datetime.fromisoformat(cleaned)
        except ValueError as exc:
            raise ValueError(_DATE_PARSE_ERROR) from exc
        return _to_utc(parsed)

    dmy_match = _DMY_DATE_RE.match(cleaned)
    if dmy_match:
        day = int(dmy_match.group(1))
        month = int(dmy_match.group(3))
        year = int(dmy_match.group(4))
        try:
            parsed = datetime(year, month, day, tzinfo=timezone.utc)
        except ValueError as exc:
            raise ValueError(_DATE_PARSE_ERROR) from exc
        return parsed

    raise ValueError(_DATE_PARSE_ERROR)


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
    commit: bool = True,
) -> tuple[Feedback | None, bool]:
    """Shared pipeline: clean, dedupe check, analyze(), and save one Feedback row.

    Returns (saved_record, is_duplicate).
    Raises ValueError if text is empty after trimming.
    """
    clean_text = text.strip()
    if not clean_text:
        raise ValueError("text is empty")

    clean_source = source.strip()
    clean_trust_level = trust_level.strip()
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
        reporter_id=clean_reporter_id,
    )
    existing = (
        db.query(Feedback.feedback_id)
        .filter(Feedback.dedupe_key == dedupe_key)
        .first()
    )
    if existing is not None:
        return None, True

    # Classify text via intelligence/analyze.py with defensive validation.
    analysis = _safe_analyze(clean_text)

    record = Feedback(
        source=clean_source,
        trust_level=clean_trust_level,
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
        analysis_version=ANALYSIS_VERSION,
        dedupe_key=dedupe_key,
    )

    db.add(record)
    if commit:
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            return None, True
        db.refresh(record)
    else:
        db.flush()

    return record, False


def process_csv_row(
    db: Session,
    row: dict,
    import_time: datetime,
    commit: bool = True,
) -> tuple[Feedback | None, bool]:
    """Validate, clean, analyze, and save one CSV row via process_and_save_feedback."""
    raw_text = str(row.get("text", "")).strip()
    if not raw_text:
        raise ValueError("text is empty")

    raw_source = str(row.get("source", "")).strip()
    source = raw_source if raw_source else "csv_upload"

    raw_trust_level = str(row.get("trust_level", "")).strip()
    trust_level = raw_trust_level if raw_trust_level else "official"
    if trust_level not in ALLOWED_TRUST_LEVELS:
        raise ValueError("invalid trust_level")

    raw_reporter = str(row.get("reporter", "")).strip()
    reporter_id = raw_reporter if raw_reporter else None
    if reporter_id is not None and len(reporter_id) > 100:
        raise ValueError("reporter must be at most 100 characters")

    created_at = parse_created_at(str(row.get("created_at", "")), import_time)

    return process_and_save_feedback(
        db=db,
        text=raw_text,
        source=source,
        trust_level=trust_level,
        created_at=created_at,
        source_record_id=str(row.get("source_record_id", "")),
        reporter_id=reporter_id,
        product_area=str(row.get("product_area", "")),
        customer=str(row.get("customer", "")),
        commit=commit,
    )
