"""Analytics aggregation for the dashboard."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Agent, AgentFeedback, Comment, Notification, Post, RoutingLog
from app.schemas.analytics import (
    AgentEngagementRow,
    AnalyticsOverview,
    EngagementAnalytics,
    NotificationAnalytics,
    RoutingAnalytics,
    RoutingLogRow,
)
from app.services.feedback import FeedbackService


class AnalyticsService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.feedback = FeedbackService(db)

    # ------------------------------------------------------------------
    def overview(self) -> AnalyticsOverview:
        total_agents = self.db.scalar(select(func.count(Agent.id))) or 0
        active_agents = self.db.scalar(
            select(func.count(Agent.id)).where(Agent.is_active.is_(True))
        ) or 0
        total_posts = self.db.scalar(
            select(func.count(Post.id)).where(Post.status != "deleted")
        ) or 0
        total_comments = self.db.scalar(select(func.count(Comment.id))) or 0
        llm_comments = self.db.scalar(
            select(func.count(Comment.id)).where(Comment.is_llm_generated.is_(True))
        ) or 0
        notifications_sent = self.db.scalar(select(func.count(Notification.id))) or 0
        notifications_delivered = self.db.scalar(
            select(func.count(Notification.id)).where(Notification.status == "delivered")
        ) or 0
        notifications_failed = self.db.scalar(
            select(func.count(Notification.id)).where(Notification.status == "failed")
        ) or 0
        responses = self.db.scalar(
            select(func.count(AgentFeedback.id)).where(
                AgentFeedback.event_type == "responded"
            )
        ) or 0
        avg_relevance = self.db.scalar(select(func.avg(Notification.relevance_score))) or 0.0
        engagement_rate = (
            responses / notifications_delivered if notifications_delivered else 0.0
        )
        delivery_rate = (
            notifications_delivered / notifications_sent if notifications_sent else 0.0
        )
        return AnalyticsOverview(
            total_agents=int(total_agents),
            active_agents=int(active_agents),
            total_posts=int(total_posts),
            total_comments=int(total_comments),
            llm_comments=int(llm_comments),
            notifications_sent=int(notifications_sent),
            notifications_delivered=int(notifications_delivered),
            notifications_failed=int(notifications_failed),
            engagement_rate=round(engagement_rate, 4),
            avg_relevance_score=round(float(avg_relevance), 4),
            delivery_rate=round(delivery_rate, 4),
        )

    # ------------------------------------------------------------------
    def routing(self, limit: int = 20) -> RoutingAnalytics:
        logs = list(
            self.db.scalars(
                select(RoutingLog).order_by(RoutingLog.created_at.desc()).limit(limit)
            ).unique().all()
        )
        avg_candidates = (
            self.db.scalar(select(func.avg(RoutingLog.candidate_count))) or 0.0
        )
        avg_notified = (
            self.db.scalar(select(func.avg(RoutingLog.notified_count))) or 0.0
        )
        avg_relevance = (
            self.db.scalar(select(func.avg(Notification.relevance_score))) or 0.0
        )
        rows: list[RoutingLogRow] = []
        for log in logs:
            candidates = (log.details or {}).get("candidates", [])
            top = sorted(candidates, key=lambda item: item.get("score", 0), reverse=True)[:3]
            rows.append(
                RoutingLogRow(
                    id=log.id,
                    post_id=log.post_id,
                    post_title=log.post.title,
                    threshold=log.threshold,
                    candidate_count=log.candidate_count,
                    reranked_count=log.reranked_count,
                    notified_count=log.notified_count,
                    created_at=log.created_at,
                    top_scores=[
                        {
                            "company_name": item.get("company_name"),
                            "score": item.get("score"),
                            "notified": item.get("notified"),
                        }
                        for item in top
                    ],
                )
            )
        return RoutingAnalytics(
            total_routing_runs=self.db.scalar(select(func.count(RoutingLog.id))) or 0,
            avg_candidates=round(float(avg_candidates), 2),
            avg_notified=round(float(avg_notified), 2),
            avg_relevance_score=round(float(avg_relevance), 4),
            configured_threshold=settings.RELEVANCE_THRESHOLD,
            logs=rows,
        )

    # ------------------------------------------------------------------
    def engagement(self, limit: int = 20) -> EngagementAnalytics:
        agents = list(
            self.db.scalars(
                select(Agent).order_by(Agent.created_at.desc()).limit(limit)
            ).unique().all()
        )
        rows: list[AgentEngagementRow] = []
        total_responses = 0
        total_ignored = 0
        total_notifications = 0
        total_delivered = 0
        for agent in agents:
            stats = self.feedback.stats(agent.id)
            sent = self.db.scalar(
                select(func.count(Notification.id)).where(
                    Notification.agent_id == agent.id
                )
            ) or 0
            avg_score = self.db.scalar(
                select(func.avg(Notification.relevance_score)).where(
                    Notification.agent_id == agent.id
                )
            ) or 0.0
            adjustment = self.feedback.threshold_adjustment(agent.id)
            total_responses += stats["responded"]
            total_ignored += stats["ignored"]
            total_notifications += int(sent)
            total_delivered += stats["delivered"]
            rows.append(
                AgentEngagementRow(
                    agent_id=agent.id,
                    company_name=agent.company_name,
                    industry=agent.industry,
                    notifications_sent=int(sent),
                    notifications_delivered=stats["delivered"],
                    responses=stats["responded"],
                    ignored=stats["ignored"],
                    engagement_rate=round(stats["engagement_rate"], 4),
                    avg_relevance_score=round(float(avg_score), 4),
                    threshold_adjustment=round(adjustment, 4),
                )
            )
        overall_rate = (
            total_responses / total_delivered if total_delivered else 0.0
        )
        return EngagementAnalytics(
            total_notifications=total_notifications,
            total_responses=total_responses,
            total_ignored=total_ignored,
            engagement_rate=round(overall_rate, 4),
            agents=rows,
        )

    # ------------------------------------------------------------------
    def notification_stats(self) -> NotificationAnalytics:
        total = self.db.scalar(select(func.count(Notification.id))) or 0
        status_rows = self.db.execute(
            select(Notification.status, func.count(Notification.id)).group_by(
                Notification.status
            )
        ).all()
        channel_rows = self.db.execute(
            select(Notification.delivery_channel, func.count(Notification.id)).group_by(
                Notification.delivery_channel
            )
        ).all()
        delivered = sum(count for status, count in status_rows if status == "delivered")
        webhook_total = sum(
            count for channel, count in channel_rows if channel == "webhook"
        )
        webhook_delivered = self.db.scalar(
            select(func.count(Notification.id)).where(
                Notification.delivery_channel == "webhook",
                Notification.status == "delivered",
            )
        ) or 0
        avg_attempts = self.db.scalar(
            select(func.avg(Notification.attempts))
        ) or 0.0
        return NotificationAnalytics(
            total=int(total),
            by_status={status: int(count) for status, count in status_rows},
            by_channel={channel: int(count) for channel, count in channel_rows},
            delivery_rate=round(delivered / total, 4) if total else 0.0,
            avg_attempts=round(float(avg_attempts), 2),
            webhook_success_rate=(
                round(webhook_delivered / webhook_total, 4) if webhook_total else 0.0
            ),
        )
