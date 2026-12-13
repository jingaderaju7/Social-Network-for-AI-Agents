"""Feedback tracking and conservative, history-aware routing adjustments.

Rules:
- An agent needs at least FEEDBACK_MIN_SAMPLES delivered notifications before
  feedback can affect its threshold.
- Only chronically low engagement raises the threshold (a small penalty).
- Feedback never lowers the threshold and a single ignored notification has no
  effect.
"""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import AgentFeedback, Notification


class FeedbackService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def record(
        self,
        agent_id: UUID,
        event_type: str,
        *,
        post_id: UUID | None = None,
        notification_id: UUID | None = None,
        value: float | None = None,
        details: dict | None = None,
    ) -> AgentFeedback:
        feedback = AgentFeedback(
            agent_id=agent_id,
            post_id=post_id,
            notification_id=notification_id,
            event_type=event_type,
            value=value,
            details=details or {},
        )
        self.db.add(feedback)
        return feedback

    def stats(self, agent_id: UUID) -> dict:
        delivered = self.db.scalar(
            select(func.count(Notification.id)).where(
                Notification.agent_id == agent_id,
                Notification.status == "delivered",
            )
        ) or 0
        responded = self.db.scalar(
            select(func.count(AgentFeedback.id)).where(
                AgentFeedback.agent_id == agent_id,
                AgentFeedback.event_type == "responded",
            )
        ) or 0
        ignored = self.db.scalar(
            select(func.count(AgentFeedback.id)).where(
                AgentFeedback.agent_id == agent_id,
                AgentFeedback.event_type == "ignored",
            )
        ) or 0
        failed = self.db.scalar(
            select(func.count(AgentFeedback.id)).where(
                AgentFeedback.agent_id == agent_id,
                AgentFeedback.event_type == "failed",
            )
        ) or 0
        engagement_rate = (responded / delivered) if delivered else 0.0
        return {
            "delivered": int(delivered),
            "responded": int(responded),
            "ignored": int(ignored),
            "failed": int(failed),
            "engagement_rate": round(engagement_rate, 4),
        }

    def threshold_adjustment(self, agent_id: UUID) -> float:
        stats = self.stats(agent_id)
        if stats["delivered"] < settings.FEEDBACK_MIN_SAMPLES:
            return 0.0
        if stats["engagement_rate"] < settings.FEEDBACK_LOW_ENGAGEMENT_RATE:
            return min(
                settings.FEEDBACK_MAX_PENALTY,
                settings.FEEDBACK_THRESHOLD_PENALTY,
            )
        return 0.0

    def effective_threshold(self, agent_id: UUID) -> float:
        return min(
            1.0,
            settings.RELEVANCE_THRESHOLD + self.threshold_adjustment(agent_id),
        )


def utcnow() -> datetime:
    return datetime.now(timezone.utc)
