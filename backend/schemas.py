from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, field_validator


class InformalFeedbackRequest(BaseModel):
    """Request body for POST /feedback/informal (Contract 3)."""

    text: str
    created_at: datetime | None = None
    product_area: str | None = None
    customer: str | None = None
    anonymous: bool = False
    reporter: str | None = None

    @field_validator("text")
    @classmethod
    def validate_text(cls, value: str) -> str:
        """Ensure feedback text is non-empty and under 2000 characters."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("text must not be empty")
        if len(cleaned) >= 2000:
            raise ValueError("text must be under 2000 characters")
        return cleaned

    @field_validator("created_at")
    @classmethod
    def normalize_created_at(cls, value: datetime | None) -> datetime | None:
        """Convert provided timestamps to UTC (naive timestamps are treated as UTC)."""
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    @field_validator("product_area", "customer")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        """Trim whitespace from optional strings and turn blanks into None."""
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned if cleaned else None

    @field_validator("reporter")
    @classmethod
    def validate_reporter(cls, value: str | None) -> str | None:
        """Trim reporter name, turn blanks into None, and enforce max 100 chars."""
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if len(cleaned) > 100:
            raise ValueError("reporter must be at most 100 characters")
        return cleaned


class FeedbackResponse(BaseModel):
    """Full feedback record returned as JSON (Contract 1)."""

    model_config = ConfigDict(from_attributes=True)

    feedback_id: int
    source: str
    trust_level: str
    source_record_id: str | None
    reporter_id: str | None
    created_at: datetime
    text: str
    product_area: str | None
    customer: str | None
    category: str
    sentiment: str
    confidence: float
    theme: str
    analysis_version: str
    dedupe_key: str


class CsvImportError(BaseModel):
    """One failed row reported by POST /import/csv."""

    row: int
    reason: str


class CsvImportResponse(BaseModel):
    """Summary returned by POST /import/csv (Contract 3)."""

    total: int
    saved: int
    duplicates: int
    failed: int
    errors: list[CsvImportError]


class FeedbackListResponse(BaseModel):
    """Paginated list of feedback records returned by GET /feedback (Contract 3)."""

    total: int
    items: list[FeedbackResponse]


class ThemeTrendPoint(BaseModel):
    """Daily count entry inside GET /themes trend."""

    date: str
    count: int


class ThemeStatsResponse(BaseModel):
    """Aggregated stats for one theme returned by GET /themes (Contract 3)."""

    theme: str
    count: int
    official_count: int
    informal_count: int
    independent_reporters: int
    trend: list[ThemeTrendPoint]
    summary: str | None = None


class ThemeRecordsResponse(BaseModel):
    """Theme records returned by GET /themes/{theme}/records (Contract 3)."""

    theme: str
    items: list[FeedbackResponse]


class DemoResetResponse(BaseModel):
    """Response returned by POST /demo/reset (Contract 3)."""

    status: str
    loaded: int

