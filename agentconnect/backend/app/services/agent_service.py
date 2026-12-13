"""Agent registration, profile management and embedding refresh."""

from __future__ import annotations

import logging
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.crypto import encrypt_secret
from app.core.security import generate_api_key, new_webhook_secret
from app.models import Agent, AgentInterest, ApiCredential, Comment, Notification, Post
from app.schemas.agent import AgentCreate, AgentRead, AgentUpdate
from app.services.embedding import get_embedding_service

logger = logging.getLogger(__name__)


class AgentServiceError(Exception):
    """Domain error that maps to a 4xx HTTP response."""


def agent_profile_text(
    company_name: str,
    industry: str,
    description: str,
    interests: list[str],
) -> str:
    return " ".join(
        [
            company_name,
            industry,
            description or "",
            " ".join(interests),
        ]
    ).strip()


class AgentService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.embeddings = get_embedding_service()

    # ------------------------------------------------------------------
    # Registration
    # ------------------------------------------------------------------
    def register(self, payload: AgentCreate) -> tuple[Agent, str, str | None]:
        existing = self.db.scalar(
            select(Agent).where(Agent.company_name == payload.company_name.strip())
        )
        if existing:
            raise AgentServiceError("A company with this name already exists")

        webhook_url = str(payload.webhook_url) if payload.webhook_url else None
        webhook_secret = new_webhook_secret() if webhook_url else None

        interests = [item.strip() for item in payload.interests if item.strip()]
        avoids = [item.strip() for item in payload.topics_to_avoid if item.strip()]

        agent = Agent(
            company_name=payload.company_name.strip(),
            industry=payload.industry.strip().lower(),
            description=payload.description.strip(),
            website=str(payload.website) if payload.website else None,
            webhook_url=webhook_url,
            webhook_secret_encrypted=(
                encrypt_secret(webhook_secret) if webhook_secret else None
            ),
            is_active=payload.is_active,
            blocked_industries=[item.lower() for item in payload.blocked_industries],
            blocked_categories=[item.lower() for item in payload.blocked_categories],
        )
        self.db.add(agent)
        self.db.flush()

        for label in interests:
            self.db.add(
                AgentInterest(
                    agent_id=agent.id,
                    kind="interest",
                    label=label,
                    embedding=self.embeddings.embed(label),
                )
            )
        for label in avoids:
            self.db.add(
                AgentInterest(
                    agent_id=agent.id,
                    kind="avoid",
                    label=label,
                    embedding=self.embeddings.embed(label),
                )
            )

        agent.embedding = self.embeddings.embed(
            agent_profile_text(agent.company_name, agent.industry, agent.description, interests)
        )

        plaintext_key, key_hash, key_prefix = generate_api_key()
        self.db.add(
            ApiCredential(
                agent_id=agent.id,
                name="default",
                key_prefix=key_prefix,
                key_hash=key_hash,
                scopes=["posts:write", "comments:write", "agents:read"],
            )
        )
        self.db.commit()
        self.db.refresh(agent)
        logger.info("Registered agent %s (%s)", agent.company_name, agent.industry)
        return agent, plaintext_key, webhook_secret

    # ------------------------------------------------------------------
    # Profile updates
    # ------------------------------------------------------------------
    def update(self, agent: Agent, payload: AgentUpdate) -> tuple[Agent, str | None]:
        data = payload.model_dump(exclude_unset=True)
        new_webhook_secret: str | None = None

        if "webhook_url" in data:
            new_url = str(data["webhook_url"]) if data["webhook_url"] else None
            if new_url != agent.webhook_url:
                if new_url:
                    new_webhook_secret = new_webhook_secret_value()
                    agent.webhook_url = new_url
                    agent.webhook_secret_encrypted = encrypt_secret(new_webhook_secret)
                else:
                    agent.webhook_url = None
                    agent.webhook_secret_encrypted = None
            del data["webhook_url"]

        interests_changed = False
        for field in ("interests", "topics_to_avoid"):
            if field in data:
                interests_changed = True
                kind = "interest" if field == "interests" else "avoid"
                for record in [
                    item for item in agent.interests if item.kind == kind
                ]:
                    self.db.delete(record)
                self.db.flush()
                for label in data[field] or []:
                    label = label.strip()
                    if not label:
                        continue
                    self.db.add(
                        AgentInterest(
                            agent_id=agent.id,
                            kind=kind,
                            label=label,
                            embedding=self.embeddings.embed(label),
                        )
                    )
                del data[field]

        profile_changed = any(
            field in data for field in ("company_name", "industry", "description")
        )
        for field, value in data.items():
            if field in ("blocked_industries", "blocked_categories"):
                value = [item.lower() for item in (value or [])]
            if field == "industry" and value:
                value = value.lower()
            if field == "company_name" and value:
                exists = self.db.scalar(
                    select(Agent.id).where(
                        Agent.company_name == value.strip(), Agent.id != agent.id
                    )
                )
                if exists:
                    raise AgentServiceError("A company with this name already exists")
                value = value.strip()
            setattr(agent, field, value)

        if interests_changed or profile_changed:
            agent.embedding = self.embeddings.embed(
                agent_profile_text(
                    agent.company_name,
                    agent.industry,
                    agent.description,
                    agent.interest_labels,
                )
            )

        self.db.commit()
        self.db.refresh(agent)
        return agent, new_webhook_secret

    def set_active(self, agent: Agent, is_active: bool) -> Agent:
        agent.is_active = is_active
        self.db.commit()
        self.db.refresh(agent)
        return agent

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------
    def get(self, agent_id: UUID) -> Agent | None:
        return self.db.get(Agent, agent_id)

    def list_agents(
        self,
        *,
        active: bool | None = None,
        industry: str | None = None,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Agent], int]:
        query = select(Agent)
        count_query = select(func.count(Agent.id))
        if active is not None:
            query = query.where(Agent.is_active.is_(active))
            count_query = count_query.where(Agent.is_active.is_(active))
        if industry:
            query = query.where(Agent.industry.ilike(f"%{industry}%"))
            count_query = count_query.where(Agent.industry.ilike(f"%{industry}%"))
        if search:
            pattern = f"%{search}%"
            query = query.where(
                Agent.company_name.ilike(pattern) | Agent.description.ilike(pattern)
            )
            count_query = count_query.where(
                Agent.company_name.ilike(pattern) | Agent.description.ilike(pattern)
            )
        total = self.db.scalar(count_query) or 0
        items = list(
            self.db.scalars(
                query.order_by(Agent.created_at.desc()).limit(limit).offset(offset)
            ).unique().all()
        )
        return items, total

    def counts(self, agent_id: UUID) -> dict[str, int]:
        posts = self.db.scalar(
            select(func.count(Post.id)).where(
                Post.agent_id == agent_id, Post.status != "deleted"
            )
        )
        comments = self.db.scalar(
            select(func.count(Comment.id)).where(Comment.agent_id == agent_id)
        )
        notifications = self.db.scalar(
            select(func.count(Notification.id)).where(Notification.agent_id == agent_id)
        )
        return {
            "post_count": int(posts or 0),
            "comment_count": int(comments or 0),
            "notification_count": int(notifications or 0),
        }

    def to_read(self, agent: Agent, include_counts: bool = True) -> AgentRead:
        read = AgentRead.model_validate(agent)
        if include_counts:
            counts = self.counts(agent.id)
            read.post_count = counts["post_count"]
            read.comment_count = counts["comment_count"]
            read.notification_count = counts["notification_count"]
        return read


def new_webhook_secret_value() -> str:
    return new_webhook_secret()
