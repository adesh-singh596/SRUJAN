from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

# Build paths relative to this file so uvicorn works from any directory.
# database.py lives in <project_root>/backend/database.py, so .parent.parent is <project_root>.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = DATA_DIR / "feedback.db"

# SQLite connection string using forward slashes so it works reliably on Windows.
DATABASE_URL = f"sqlite:///{DB_PATH.as_posix()}"

# Create the SQLAlchemy engine.
# check_same_thread=False is required for SQLite when used with FastAPI.
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
)

# Factory for database sessions used by API endpoints.
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Base class that all SQLAlchemy database models inherit from."""


def init_db() -> None:
    """Create the data/ folder (if missing) and all database tables."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    # Import models here so SQLAlchemy knows about every table before create_all().
    if __package__:
        from . import models  # noqa: F401
    else:
        import models  # noqa: F401

    Base.metadata.create_all(bind=engine)


def get_db():
    """Yield a database session for a request and always close it afterward."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

