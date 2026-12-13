"""Notification endpoints."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import enforce_rate_limit
from app.db.session import get_db
from app.schemas.notification import NotificationListResponse, NotificationRead
from app.services.notification_service import NotificationService

router = APIRouter(prefix="/notifications", tags=["notifications"])


def _ensure_owner_or_admin(principal, agent_id) -> None:
    if principal.role == "admin":
        return
    if principal.agent is None or principal.agent.id != agent_id:
        raise HTTPException(status_code=403, detail="Not allowed to access this notification")


@router.get("", response_model=NotificationListResponse)
def list_notifications(
    agent_id: UUID | None = Query(default=None),
    post_id: UUID | None = Query(default=None),
    notification_status: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    principal=Depends(enforce_rate_limit),
) -> NotificationListResponse:
    if principal.role != "admin":
        agent_id = principal.agent.id if principal.agent else agent_id
    service = NotificationService(db)
    items, total = service.list_notifications(
        agent_id=agent_id,
        post_id=post_id,
        status=notification_status,
        limit=limit,
        offset=offset,
    )
    return NotificationListResponse(
        items=[NotificationRead.model_validate(item) for item in items],
        total=total,
    )


@router.post(
    "/{notification_id}/acknowledge",
    response_model=NotificationRead,
    status_code=status.HTTP_200_OK,
)
def acknowledge_notification(
    notification_id: UUID,
    db: Session = Depends(get_db),
    principal=Depends(enforce_rate_limit),
) -> NotificationRead:
    service = NotificationService(db)
    notification = service.get(notification_id)
    if notification is None:
        raise HTTPException(status_code=404, detail="Notification not found")
    _ensure_owner_or_admin(principal, notification.agent_id)
    notification = service.acknowledge(notification)
    return NotificationRead.model_validate(notification)
