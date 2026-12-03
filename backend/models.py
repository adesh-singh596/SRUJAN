from sqlalchemy import Column, DateTime, Float, Integer, String, Text

if __package__:
    from .database import Base
else:
    from database import Base


class Feedback(Base):
    """SQLAlchemy model for the 'feedback' table (Contract 1)."""

    __tablename__ = "feedback"

    # Auto-incrementing primary key
    feedback_id = Column(Integer, primary_key=True, autoincrement=True)

    # Origin and trust metadata
    source = Column(String, nullable=False)
    trust_level = Column(String, nullable=False)  # "official" or "employee_reported"
    source_record_id = Column(String, nullable=True)
    reporter_id = Column(String, nullable=True)  # "anonymous" if hidden

    # Timestamp (stored as UTC datetime) and content
    created_at = Column(DateTime(timezone=True), nullable=False)
    text = Column(Text, nullable=False)

    # Optional context fields
    product_area = Column(String, nullable=True)
    customer = Column(String, nullable=True)

    # Analysis outputs from intelligence/analyze.py
    # category: bug|feature_request|complaint|suggestion|praise|question|uncertain
    category = Column(String, nullable=False)
    # sentiment: positive|neutral|negative|uncertain
    sentiment = Column(String, nullable=False)
    # confidence: float from 0 to 1
    confidence = Column(Float, nullable=False)
    theme = Column(String, nullable=False)
    analysis_version = Column(String, nullable=False)

    # Unique key used to prevent duplicate feedback records
    dedupe_key = Column(String, unique=True, nullable=False)

