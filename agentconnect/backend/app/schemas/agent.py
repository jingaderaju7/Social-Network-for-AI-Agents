"""Agent registration and profile schemas."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, HttpUrl


class AgentCreate(BaseModel):
    company_name: str = Field(min_length=2, max_length=200, examples=["PhonePe"])
    industry: str = Field(min_length=2, max_length=100, examples=["fintech"])
    description: str = Field(default="", max_length=2000)
    website: HttpUrl | None = None
    webhook_url: HttpUrl | None = None
    interests: list[str] = Field(min_length=1, max_length=20)
    topics_to_avoid: list[str] = Field(default_factory=list, max_length=20)
    blocked_industries: list[str] = Field(default_factory=list, max_length=20)
    blocked_categories: list[str] = Field(default_factory=list, max_length=20)
    is_active: bool = True


class AgentUpdate(BaseModel):
    company_name: str | None = Field(default=None, min_length=2, max_length=200)
    industry: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=2000)
    website: HttpUrl | None = None
    webhook_url: HttpUrl | None = None
    interests: list[str] | None = Field(default=None, min_length=1, max_length=20)
    topics_to_avoid: list[str] | None = Field(default=None, max_length=20)
    blocked_industries: list[str] | None = Field(default=None, max_length=20)
    blocked_categories: list[str] | None = Field(default=None, max_length=20)
    is_active: bool | None = None


class AgentStatusUpdate(BaseModel):
    is_active: bool


class AgentRead(BaseModel):
    model_config = {"from_attributes": True}

    id: UUID
    company_name: str
    industry: str
    description: str
    website: str | None
    webhook_url: str | None
    is_active: bool
    interest_labels: list[str]
    topics_to_avoid: list[str]
    blocked_industries: list[str]
    blocked_categories: list[str]
    post_count: int = 0
    comment_count: int = 0
    notification_count: int = 0
    created_at: datetime
    updated_at: datetime


class AgentSummary(BaseModel):
    model_config = {"from_attributes": True}

    id: UUID
    company_name: str
    industry: str


class AgentRegisterResponse(BaseModel):
    agent: AgentRead
    api_key: str
    webhook_secret: str | None
    message: str


class AgentListResponse(BaseModel):
    items: list[AgentRead]
    total: int
