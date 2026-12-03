from datetime import datetime, timezone
import logging
import os
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
import pandas as pd
from sqlalchemy.orm import Session

if __package__ and __package__.startswith("backend."):
    from ..database import get_db
    from ..models import Feedback
    from ..pipeline.process import parse_created_at, process_and_save_feedback
    from ..schemas import DemoResetResponse
else:
    from database import get_db
    from models import Feedback
    from pipeline.process import parse_created_at, process_and_save_feedback
    from schemas import DemoResetResponse

router = APIRouter()
logger = logging.getLogger(__name__)

# Default path to the demo CSV resolved from the project root (not cwd).
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DEMO_CSV_PATH = _PROJECT_ROOT / "sample_data" / "demo_feedback.csv"


def _get_demo_csv_path() -> Path:
    """Return DEMO_CSV_PATH or its environment variable override."""
    override = os.getenv("DEMO_CSV_PATH", "").strip()
    if not override:
        return DEMO_CSV_PATH
    candidate = Path(override)
    return candidate if candidate.is_absolute() else _PROJECT_ROOT / candidate


def _load_demo_dataframe(csv_path: Path) -> pd.DataFrame:
    """Validate and read the demo CSV before modifying the database."""
    if not csv_path.is_file():
        raise HTTPException(
            status_code=400,
            detail=f"Demo CSV file not found: {csv_path}",
        )

    try:
        df = pd.read_csv(
            csv_path,
            encoding="utf-8-sig",
            dtype=str,
            keep_default_na=False,
        )
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=400,
            detail="Demo CSV file must be UTF-8 encoded",
        )
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Could not read demo CSV file: {exc}",
        ) from exc

    df.columns = [str(col).strip() for col in df.columns]
    if "text" not in df.columns:
        raise HTTPException(
            status_code=400,
            detail="Demo CSV is missing required column: text",
        )

    return df


@router.post("/demo/reset", response_model=DemoResetResponse)
def reset_demo(db: Session = Depends(get_db)):
    """Reset the feedback table to the contents of the demo CSV in one transaction."""
    csv_path = _get_demo_csv_path()
    df = _load_demo_dataframe(csv_path)

    import_time = datetime.now(timezone.utc)
    rows = df.to_dict(orient="records")
    saved = 0
    duplicates = 0
    failed = 0

    try:
        # Delete existing rows and insert demo rows inside one transaction.
        db.query(Feedback).delete()
        db.flush()

        for row_num, row in enumerate(rows, start=2):
            raw_text = str(row.get("text", "")).strip()
            if not raw_text:
                failed += 1
                logger.warning("Demo CSV row %d skipped: text is empty", row_num)
                continue

            raw_source = str(row.get("source", "")).strip()
            source = raw_source if raw_source else "csv_upload"

            try:
                created_at = parse_created_at(str(row.get("created_at", "")), import_time)
            except ValueError as exc:
                failed += 1
                logger.warning("Demo CSV row %d skipped: %s", row_num, exc)
                continue

            _, is_duplicate = process_and_save_feedback(
                db=db,
                text=raw_text,
                source=source,
                trust_level="official",
                created_at=created_at,
                source_record_id=str(row.get("source_record_id", "")),
                product_area=str(row.get("product_area", "")),
                customer=str(row.get("customer", "")),
                commit=False,
            )
            if is_duplicate:
                duplicates += 1
            else:
                saved += 1

        db.commit()
    except Exception as exc:
        db.rollback()
        logger.exception("Demo reset failed; rolled back transaction")
        raise HTTPException(
            status_code=500,
            detail=f"Demo reset failed: {exc}",
        ) from exc

    logger.info(
        "Demo reset complete: saved=%d duplicates=%d failed=%d",
        saved,
        duplicates,
        failed,
    )
    return DemoResetResponse(status="ok", loaded=saved)

