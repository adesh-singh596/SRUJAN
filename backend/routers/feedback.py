from datetime import datetime, timezone

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

if __package__ and __package__.startswith("backend."):
    from ..database import get_db
    from ..models import Feedback
    from ..pipeline.analyze_stub import run_analysis
    from ..pipeline.dedupe import make_dedupe_key
    from ..schemas import FeedbackResponse, InformalFeedbackRequest
else:
    from database import get_db
    from models import Feedback
    from pipeline.analyze_stub import run_analysis
    from pipeline.dedupe import make_dedupe_key
    from schemas import FeedbackResponse, InformalFeedbackRequest

router = APIRouter()


@router.post("/feedback/informal", response_model=FeedbackResponse)
def create_informal_feedback(
    payload: InformalFeedbackRequest,
    db: Session = Depends(get_db),
):
    """Save one employee-reported informal feedback note and return it as JSON."""
    source = "informal"
    trust_level = "employee_reported"
    created_at = payload.created_at or datetime.now(timezone.utc)
    reporter_id = "anonymous" if payload.anonymous else None

    # Compute dedupe key from lowercased trimmed text + UTC date + source.
    dedupe_key = make_dedupe_key(
        text=payload.text,
        created_at=created_at,
        source=source,
    )

    # Classify text via intelligence/analyze.py (or temporary stub if missing).
    analysis, analysis_version = run_analysis(payload.text)

    record = Feedback(
        source=source,
        trust_level=trust_level,
        source_record_id=None,
        reporter_id=reporter_id,
        created_at=created_at,
        text=payload.text,
        product_area=payload.product_area,
        customer=payload.customer,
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
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"error": "Duplicate feedback", "details": []},
        )

    db.refresh(record)
    return record

