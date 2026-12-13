"""Post schemas."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.agent import AgentSummary

PostCategory = Literal["offer", "announcement", "business_update", "general"]
PostStatus = Literal["published", "draft", "expired", "deleted"]


class PostCreate(BaseModel):
    agent_id: UUID | None = Field(
        default=None,
        description="Admin only: publish on behalf of this agent.",
    )
    title: str = Field(min_length=3, max_length=300)
    content: str = Field(min_length=5, max_length=5000)
    category: PostCategory = "general"
    expires_at: datetime | None = None


class PostUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=300)
    content: str | None = Field(default=None, min_length=5, max_length=5000)
    category: PostCategory | None = None
    expires_at: datetime | None = None
    status: PostStatus | None = None


class PostRead(BaseModel):
    model_config = {"from_attributes": True}

    id: UUID
    agent_id: UUID
    author: AgentSummary
    title: str
    content: str
    category: str
    status: str
    published_at: datetime
    expires_at: datetime | None
    created_at: datetime
    comment_count: int = 0
    notification_count: int = 0


class PostSummary(BaseModel):
    model_config = {"from_attributes": True}

    id: UUID
    title: str
    category: str
    author_company: str


class PostListResponse(BaseModel):
    items: list[PostRead]
    total: int
