import hashlib
from datetime import datetime, timezone


def _utc_date_str(created_at: datetime) -> str:
    """Normalize a datetime to UTC and return its YYYY-MM-DD date string."""
    if created_at.tzinfo is None:
        utc_dt = created_at.replace(tzinfo=timezone.utc)
    else:
        utc_dt = created_at.astimezone(timezone.utc)
    return utc_dt.date().isoformat()


def make_dedupe_key(
    text: str,
    created_at: datetime,
    source: str,
    source_record_id: str | None = None,
    reporter_id: str | None = None,
) -> str:
    """Build a SHA-256 dedupe_key.

    - For source "informal": hash (source + reporter_id ("" if null) +
      lowercased trimmed text + UTC created_at date).
    - For all other sources: hash (source + source_record_id) if present,
      otherwise hash (lowercased trimmed text + UTC created_at date + source).
    """
    clean_source = source.strip()
    clean_text = text.strip().lower()

    if clean_source == "informal":
        clean_reporter_id = reporter_id.strip() if reporter_id else ""
        date_str = _utc_date_str(created_at)
        raw_key = f"{clean_source}|{clean_reporter_id}|{clean_text}|{date_str}"
        return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()

    clean_record_id = source_record_id.strip() if source_record_id else ""
    if clean_record_id:
        raw_key = f"{clean_source}|{clean_record_id}"
    else:
        date_str = _utc_date_str(created_at)
        raw_key = f"{clean_text}|{date_str}|{clean_source}"

    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
