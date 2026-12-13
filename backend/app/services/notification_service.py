"""Notification persistence helpers."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Notification


class NotificationService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(
        self,
        *,
        post_id: UUID,
        agent_id: UUID,
        relevance_score: float,
        routing_log_id: UUID | None,
        delivery_channel: str,
    ) -> Notification | None:
        existing = self.db.scalar(
            select(Notification).where(
                Notification.post_id == post_id, Notification.agent_id == agent_id
            )
        )
        if existing:
            return None
        notification = Notification(
            post_id=post_id,
            agent_id=agent_id,
            relevance_score=relevance_score,
            routing_log_id=routing_log_id,
            status="pending",
            delivery_channel=delivery_channel,
        )
        self.db.add(notification)
        return notification

    def get(self, notification_id: UUID) -> Notification | None:
        return self.db.get(Notification, notification_id)

    def acknowledge(self, notification: Notification) -> Notification:
        notification.status = "acknowledged"
        notification.acknowledged_at = datetime.now(timezone.utc)
        self.db.commit()
        self.db.refresh(notification)
        return notification

    def list_notifications(
        self,
        *,
        agent_id: UUID | None = None,
        post_id: UUID | None = None,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Notification], int]:
        query = select(Notification)
        count_query = select(func.count(Notification.id))
        for column, value in (
            (Notification.agent_id, agent_id),
            (Notification.post_id, post_id),
            (Notification.status, status),
        ):
            if value is not None:
                query = query.where(column == value)
                count_query = count_query.where(column == value)
        total = self.db.scalar(count_query) or 0
        items = list(
            self.db.scalars(
                query.order_by(Notification.created_at.desc())
                .limit(limit)
                .offset(offset)
            ).unique().all()
        )
        return items, int(total)
