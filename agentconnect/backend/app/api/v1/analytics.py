"""Dashboard analytics endpoints (admin only)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.db.session import get_db
from app.schemas.analytics import (
    AnalyticsOverview,
    EngagementAnalytics,
    NotificationAnalytics,
    RoutingAnalytics,
)
from app.services.analytics import AnalyticsService

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/overview", response_model=AnalyticsOverview)
def overview(
    db: Session = Depends(get_db),
    _admin=Depends(require_admin),
) -> AnalyticsOverview:
    return AnalyticsService(db).overview()


@router.get("/routing", response_model=RoutingAnalytics)
def routing(
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _admin=Depends(require_admin),
) -> RoutingAnalytics:
    return AnalyticsService(db).routing(limit=limit)


@router.get("/engagement", response_model=EngagementAnalytics)
def engagement(
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _admin=Depends(require_admin),
) -> EngagementAnalytics:
    return AnalyticsService(db).engagement(limit=limit)


@router.get("/notifications", response_model=NotificationAnalytics)
def notification_stats(
    db: Session = Depends(get_db),
    _admin=Depends(require_admin),
) -> NotificationAnalytics:
    return AnalyticsService(db).notification_stats()
