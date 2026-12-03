import hashlib
from datetime import datetime, timezone


def make_dedupe_key(
    text: str,
    created_at: datetime,
    source: str,
    source_record_id: str | None = None,
) -> str:
    """Build a SHA-256 dedupe_key following the DEDUPE RULE in docs/PROJECT_BRIEF.md.

    - If source_record_id is present, hash (source + source_record_id).
    - Otherwise, hash (lowercased trimmed text + UTC created_at date + source).
    """
    clean_source = source.strip()
    clean_record_id = source_record_id.strip() if source_record_id else ""

    if clean_record_id:
        raw_key = f"{clean_source}|{clean_record_id}"
    else:
        # Normalize datetime to UTC so the calendar date is always consistent.
        if created_at.tzinfo is None:
            utc_dt = created_at.replace(tzinfo=timezone.utc)
        else:
            utc_dt = created_at.astimezone(timezone.utc)

        clean_text = text.strip().lower()
        date_str = utc_dt.date().isoformat()
        raw_key = f"{clean_text}|{date_str}|{clean_source}"

    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()

