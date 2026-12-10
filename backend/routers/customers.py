from collections import Counter, defaultdict
from typing import Any, Literal

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

if __package__ and __package__.startswith("backend."):
    from ..database import get_db
    from ..llm.chat import answer_question
    from ..llm.insights import build_insight
    from ..models import Feedback
else:
    from database import get_db
    from llm.chat import answer_question
    from llm.insights import build_insight
    from models import Feedback

router = APIRouter()


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    question: str
    history: list[ChatMessage] = Field(default_factory=list)
    insight: dict[str, Any] | None = None
    scope: Literal["open", "records_only"] = "open"


def _normalize_customer(name: str) -> str:
    """Normalize a customer name: strip, lowercase, and remove spaces and dots."""
    return name.strip().lower().replace(" ", "").replace(".", "")


def _row_to_record(row: Feedback) -> dict:
    """Convert a Feedback ORM row to the dict shape expected by build_insight()."""
    created_at = row.created_at.isoformat() if row.created_at is not None else ""
    return {
        "feedback_id": row.feedback_id,
        "text": row.text,
        "trust_level": row.trust_level,
        "category": row.category,
        "sentiment": row.sentiment,
        "theme": row.theme,
        "created_at": created_at,
    }


@router.get("/customers")
def list_customers(db: Session = Depends(get_db)):
    """List distinct normalized customers with their record counts, sorted descending."""
    rows = db.query(Feedback).filter(Feedback.customer.isnot(None)).all()

    spelling_counts: dict[str, Counter[str]] = defaultdict(Counter)
    for row in rows:
        if not row.customer:
            continue
        norm = _normalize_customer(row.customer)
        if not norm:
            continue
        spelling_counts[norm][row.customer.strip()] += 1

    results = []
    for norm, counts in spelling_counts.items():
        display_name = counts.most_common(1)[0][0]
        total = sum(counts.values())
        results.append({"customer": display_name, "record_count": total})

    results.sort(key=lambda item: (-item["record_count"], item["customer"].lower()))
    return results


def _get_customer_records(customer: str, db: Session) -> list[dict]:
    """Fetch and convert all feedback records matching a normalized customer name."""
    target = _normalize_customer(customer)
    if not target:
        return []

    rows = (
        db.query(Feedback)
        .filter(Feedback.customer.isnot(None))
        .order_by(Feedback.created_at.desc(), Feedback.feedback_id.desc())
        .all()
    )
    return [
        _row_to_record(row)
        for row in rows
        if row.customer and _normalize_customer(row.customer) == target
    ]


@router.get("/customers/{customer}/insights")
def get_customer_insights(
    customer: str,
    db: Session = Depends(get_db),
):
    """Return structured insights for a customer across matching feedback records."""
    records = _get_customer_records(customer, db)

    try:
        return build_insight(customer, records)
    except Exception as exc:
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content={"error": f"Failed to generate customer insights: {exc}", "details": []},
        )


@router.post("/customers/{customer}/chat")
def chat_with_customer(
    customer: str,
    body: ChatRequest,
    db: Session = Depends(get_db),
):
    """Answer a follow-up question about one customer using their feedback records."""
    try:
        records = _get_customer_records(customer, db)
        history = [{"role": msg.role, "content": msg.content} for msg in body.history]
        return answer_question(
            customer,
            records,
            history,
            body.question,
            insight=body.insight,
            scope=body.scope,
        )
    except Exception as exc:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": f"Failed to answer customer question: {exc}", "details": []},
        )
