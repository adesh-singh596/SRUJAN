from collections import Counter, defaultdict
from datetime import timezone

from fastapi import HTTPException
from sqlalchemy.orm import Session

if __package__ and __package__.startswith("backend."):
    from ..models import Feedback
    from ..routers.feedback import build_feedback_query
else:
    from models import Feedback
    from routers.feedback import build_feedback_query


def _record_utc_date(record: Feedback) -> str:
    """Return the record's created_at UTC calendar date as YYYY-MM-DD."""
    dt = record.created_at
    if dt.tzinfo is None:
        return dt.date().isoformat()
    return dt.astimezone(timezone.utc).date().isoformat()


def get_theme_stats(db: Session, include_uncertain: bool = False) -> list[dict]:
    """Aggregate feedback counts, reporter counts, and daily trends by theme."""
    query = build_feedback_query(db=db)
    if not include_uncertain:
        query = query.filter(Feedback.theme != "uncertain")

    records = query.all()

    grouped: dict[str, list[Feedback]] = defaultdict(list)
    for record in records:
        grouped[record.theme].append(record)

    results: list[dict] = []
    for theme, items in grouped.items():
        official_count = 0
        informal_count = 0
        informal_reporters: set[str] = set()
        daily_counts: Counter[str] = Counter()

        for item in items:
            if item.trust_level == "official":
                official_count += 1
            elif item.trust_level == "employee_reported":
                informal_count += 1
                if item.reporter_id is not None:
                    # "anonymous" is one distinct string, so all anonymous notes count as at most 1.
                    informal_reporters.add(item.reporter_id)

            daily_counts[_record_utc_date(item)] += 1

        # Trend sorted oldest date first.
        trend = [
            {"date": day, "count": daily_counts[day]}
            for day in sorted(daily_counts.keys())
        ]

        results.append(
            {
                "theme": theme,
                "count": len(items),
                "official_count": official_count,
                "informal_count": informal_count,
                "independent_reporters": len(informal_reporters),
                "trend": trend,
                "summary": None,
            }
        )

    # Sort highest count first (tie-break alphabetically by theme).
    results.sort(key=lambda entry: (-entry["count"], entry["theme"]))
    return results


def get_theme_records(
    db: Session,
    theme: str,
    limit: int = 50,
    offset: int = 0,
) -> list[Feedback]:
    """Return paginated records for one theme, newest first, or 404 if unknown."""
    if limit < 1 or limit > 200:
        raise HTTPException(
            status_code=400,
            detail="limit must be between 1 and 200",
        )
    if offset < 0:
        raise HTTPException(
            status_code=400,
            detail="offset must be 0 or greater",
        )

    clean_theme = theme.strip()
    if not clean_theme:
        raise HTTPException(status_code=404, detail="Theme not found")

    query = build_feedback_query(db=db, theme=clean_theme)
    if query.count() == 0:
        raise HTTPException(status_code=404, detail="Theme not found")

    return (
        query.order_by(Feedback.created_at.desc(), Feedback.feedback_id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

