from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

if __package__ and __package__.startswith("backend."):
    from ..database import get_db
    from ..schemas import ThemeRecordsResponse, ThemeStatsResponse
    from ..services.theme_stats import get_theme_records, get_theme_stats
else:
    from database import get_db
    from schemas import ThemeRecordsResponse, ThemeStatsResponse
    from services.theme_stats import get_theme_records, get_theme_stats

router = APIRouter()


@router.get("/themes", response_model=list[ThemeStatsResponse])
def list_themes(
    include_uncertain: bool = False,
    db: Session = Depends(get_db),
):
    """Return aggregated theme statistics sorted by count descending."""
    return get_theme_stats(db=db, include_uncertain=include_uncertain)


@router.get("/themes/{theme}/records", response_model=ThemeRecordsResponse)
def list_theme_records(
    theme: str,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db),
):
    """Return newest-first feedback records belonging to a specific theme."""
    items = get_theme_records(db=db, theme=theme, limit=limit, offset=offset)
    return ThemeRecordsResponse(theme=theme.strip(), items=items)

