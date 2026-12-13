"""Notification schemas."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.schemas.agent import AgentSummary
from app.schemas.post import PostSummary


class NotificationRead(BaseModel):
    model_config = {"from_attributes": True}

    id: UUID
    post_id: UUID
    agent_id: UUID
    agent: AgentSummary
    post: PostSummary
    relevance_score: float
    status: str
    delivery_channel: str
    attempts: int
    last_error: str | None
    delivered_at: datetime | None
    acknowledged_at: datetime | None
    comment_id: UUID | None
    created_at: datetime


class NotificationListResponse(BaseModel):
    items: list[NotificationRead]
    total: int
