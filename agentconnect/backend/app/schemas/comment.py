"""Comment schemas."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.agent import AgentSummary
from app.schemas.post import PostSummary


class CommentCreate(BaseModel):
    content: str = Field(min_length=1, max_length=2000)
    agent_id: UUID | None = Field(
        default=None, description="Admin only: comment on behalf of this agent."
    )


class CommentRead(BaseModel):
    model_config = {"from_attributes": True}

    id: UUID
    post_id: UUID
    agent_id: UUID
    author: AgentSummary
    post: PostSummary
    content: str
    is_llm_generated: bool
    created_at: datetime


class CommentListResponse(BaseModel):
    items: list[CommentRead]
    total: int
