from datetime import datetime, timezone
import io

from dateutil import parser as date_parser
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
import pandas as pd
from sqlalchemy.orm import Session

if __package__ and __package__.startswith("backend."):
    from ..database import get_db
    from ..pipeline.process import process_and_save_feedback
    from ..schemas import CsvImportError, CsvImportResponse
else:
    from database import get_db
    from pipeline.process import process_and_save_feedback
    from schemas import CsvImportError, CsvImportResponse

router = APIRouter()

MAX_FILE_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_ROWS = 5000


def _parse_created_at(raw_value: str, default_dt: datetime) -> datetime:
    """Parse a date string into UTC datetime, or return default_dt if blank."""
    cleaned = raw_value.strip()
    if not cleaned:
        return default_dt

    try:
        parsed = date_parser.parse(cleaned)
    except (ValueError, OverflowError) as exc:
        raise ValueError(f"Invalid created_at date: {cleaned}") from exc

    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


@router.post("/import/csv", response_model=CsvImportResponse)
async def import_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Import feedback rows from an uploaded UTF-8 CSV file."""
    filename = (file.filename or "").strip()
    if not filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are allowed")

    raw_bytes = await file.read()
    if len(raw_bytes) > MAX_FILE_BYTES:
        raise HTTPException(status_code=400, detail="File exceeds 5 MB limit")
    if len(raw_bytes) == 0:
        raise HTTPException(status_code=400, detail="CSV file is empty")

    # Decode UTF-8 (utf-8-sig also strips Excel's BOM) so Hindi/Marathi text stays intact.
    try:
        decoded_text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="File must be UTF-8 encoded")

    # Read every column as text so IDs, dates, and blanks are not auto-converted.
    try:
        df = pd.read_csv(io.StringIO(decoded_text), dtype=str, keep_default_na=False)
    except Exception:
        raise HTTPException(status_code=400, detail="Could not parse CSV file")

    df.columns = [str(col).strip() for col in df.columns]
    if "text" not in df.columns:
        raise HTTPException(status_code=400, detail="Missing required column: text")

    if len(df) > MAX_ROWS:
        raise HTTPException(
            status_code=400,
            detail=f"CSV exceeds maximum of {MAX_ROWS} rows",
        )

    import_time = datetime.now(timezone.utc)
    rows = df.to_dict(orient="records")
    total = len(rows)
    saved = 0
    duplicates = 0
    failed = 0
    errors: list[CsvImportError] = []

    # Header is spreadsheet row 1, so the first data row is row 2.
    for row_num, row in enumerate(rows, start=2):
        try:
            raw_text = str(row.get("text", "")).strip()
            if not raw_text:
                failed += 1
                errors.append(CsvImportError(row=row_num, reason="text is empty"))
                continue

            raw_source = str(row.get("source", "")).strip()
            source = raw_source if raw_source else "csv_upload"
            created_at = _parse_created_at(str(row.get("created_at", "")), import_time)

            _, is_duplicate = process_and_save_feedback(
                db=db,
                text=raw_text,
                source=source,
                trust_level="official",
                created_at=created_at,
                source_record_id=str(row.get("source_record_id", "")),
                product_area=str(row.get("product_area", "")),
                customer=str(row.get("customer", "")),
            )
            if is_duplicate:
                duplicates += 1
            else:
                saved += 1
        except Exception as exc:
            db.rollback()
            failed += 1
            errors.append(CsvImportError(row=row_num, reason=str(exc)))

    return CsvImportResponse(
        total=total,
        saved=saved,
        duplicates=duplicates,
        failed=failed,
        errors=errors,
    )

