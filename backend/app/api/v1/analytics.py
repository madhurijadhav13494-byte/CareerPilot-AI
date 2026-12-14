from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.analytics import AnalyticsDashboardResponse
from app.services.analytics import build_analytics_dashboard

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/dashboard", response_model=AnalyticsDashboardResponse)
def get_analytics_dashboard(
    days: int | None = Query(default=None, ge=1, le=365),
    source_provider: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return pipeline conversion, outreach response, source efficacy, and AI recommendations."""
    return build_analytics_dashboard(
        db=db,
        user_id=current_user.id,
        days=days,
        source_provider=source_provider or None,
    )
