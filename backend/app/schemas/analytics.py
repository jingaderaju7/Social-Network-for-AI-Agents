"""Analytics schemas."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class AnalyticsOverview(BaseModel):
    total_agents: int
    active_agents: int
    total_posts: int
    total_comments: int
    llm_comments: int
    notifications_sent: int
    notifications_delivered: int
    notifications_failed: int
    engagement_rate: float
    avg_relevance_score: float
    delivery_rate: float


class RoutingLogRow(BaseModel):
    model_config = {"from_attributes": True}

    id: UUID
    post_id: UUID
    post_title: str
    threshold: float
    candidate_count: int
    reranked_count: int
    notified_count: int
    created_at: datetime
    top_scores: list[dict]


class RoutingAnalytics(BaseModel):
    total_routing_runs: int
    avg_candidates: float
    avg_notified: float
    avg_relevance_score: float
    configured_threshold: float
    logs: list[RoutingLogRow]


class AgentEngagementRow(BaseModel):
    agent_id: UUID
    company_name: str
    industry: str
    notifications_sent: int
    notifications_delivered: int
    responses: int
    ignored: int
    engagement_rate: float
    avg_relevance_score: float
    threshold_adjustment: float


class EngagementAnalytics(BaseModel):
    total_notifications: int
    total_responses: int
    total_ignored: int
    engagement_rate: float
    agents: list[AgentEngagementRow]


class NotificationAnalytics(BaseModel):
    total: int
    by_status: dict[str, int]
    by_channel: dict[str, int]
    delivery_rate: float
    avg_attempts: float
    webhook_success_rate: float
