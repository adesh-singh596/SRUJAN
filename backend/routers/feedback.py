from datetime import datetime, timezone

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

if __package__ and __package__.startswith("backend."):
    from ..database import get_db
    from ..pipeline.process import process_and_save_feedback
    from ..schemas import FeedbackResponse, InformalFeedbackRequest
else:
    from database import get_db
    from pipeline.process import process_and_save_feedback
    from schemas import FeedbackResponse, InformalFeedbackRequest

router = APIRouter()


@router.post("/feedback/informal", response_model=FeedbackResponse)
def create_informal_feedback(
    payload: InformalFeedbackRequest,
    db: Session = Depends(get_db),
):
    """Save one employee-reported informal feedback note and return it as JSON."""
    created_at = payload.created_at or datetime.now(timezone.utc)
    reporter_id = "anonymous" if payload.anonymous else None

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
