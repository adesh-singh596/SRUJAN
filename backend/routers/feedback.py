from datetime import datetime, timedelta, timezone
import re

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

if __package__ and __package__.startswith("backend."):
    from ..database import get_db
    from ..models import Feedback
    from ..pipeline.process import process_and_save_feedback
    from ..schemas import (
        FeedbackListResponse,
        FeedbackResponse,
        InformalFeedbackRequest,
    )
else:
    from database import get_db
    from models import Feedback
    from pipeline.process import process_and_save_feedback
    from schemas import (
        FeedbackListResponse,
        FeedbackResponse,
        InformalFeedbackRequest,
    )

router = APIRouter()


def _parse_date(raw_date: str, param_name: str) -> datetime:
    """Parse a strict YYYY-MM-DD string into a midnight UTC datetime."""
    cleaned = raw_date.strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", cleaned):
        raise HTTPException(
            status_code=400,
            detail=f"Invalid {param_name} format. Expected YYYY-MM-DD",
        )
    try:
        parsed = datetime.strptime(cleaned, "%Y-%m-%d")
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid {param_name} date: {cleaned}",
        ) from exc
    return parsed.replace(tzinfo=timezone.utc)


def build_feedback_query(
    db: Session,
    source: str | None = None,
    category: str | None = None,
    sentiment: str | None = None,
    theme: str | None = None,
    trust_level: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
):
    """Build a filtered SQLAlchemy query for the feedback table."""
    query = db.query(Feedback)

    exact_filters = (
        (Feedback.source, source),
        (Feedback.category, category),
        (Feedback.sentiment, sentiment),
        (Feedback.theme, theme),
        (Feedback.trust_level, trust_level),
    )
    for column, value in exact_filters:
        if value is not None and value.strip():
            query = query.filter(column == value.strip())

    if date_from is not None and date_from.strip():
        start_dt = _parse_date(date_from, "date_from")
        query = query.filter(Feedback.created_at >= start_dt)

    if date_to is not None and date_to.strip():
        end_start_dt = _parse_date(date_to, "date_to")
        # Include the entire date_to calendar day up to 23:59:59.999999 UTC.
        query = query.filter(Feedback.created_at < end_start_dt + timedelta(days=1))

    return query


@router.post("/feedback/informal", response_model=FeedbackResponse)
def create_informal_feedback(
    payload: InformalFeedbackRequest,
    db: Session = Depends(get_db),
):
    """Save one employee-reported informal feedback note and return it as JSON."""
    created_at = payload.created_at or datetime.now(timezone.utc)
    reporter_id = "anonymous" if payload.anonymous else payload.reporter

    record, is_duplicate = process_and_save_feedback(
        db=db,
        text=payload.text,
        source="informal",
        trust_level="employee_reported",
        created_at=created_at,
        reporter_id=reporter_id,
        product_area=payload.product_area,
        customer=payload.customer,
    )
    if is_duplicate:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"error": "Duplicate feedback", "details": []},
        )

    return record


@router.get("/feedback", response_model=FeedbackListResponse)
def list_feedback(
    source: str | None = None,
    category: str | None = None,
    sentiment: str | None = None,
    theme: str | None = None,
    trust_level: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db),
):
    """List feedback records with optional filters, sorting, and pagination."""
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

    query = build_feedback_query(
        db=db,
        source=source,
        category=category,
        sentiment=sentiment,
        theme=theme,
        trust_level=trust_level,
        date_from=date_from,
        date_to=date_to,
    )

    total = query.count()
    items = (
        query.order_by(Feedback.created_at.desc(), Feedback.feedback_id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return FeedbackListResponse(total=total, items=items)
