"""Comment creation and retrieval with duplicate prevention."""

from __future__ import annotations

import hashlib
import re
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models import Agent, Comment, Post
from app.schemas.comment import CommentRead


class DuplicateCommentError(Exception):
    pass


def normalize_content(content: str) -> str:
    return re.sub(r"\s+", " ", content or "").strip()


def content_hash(content: str) -> str:
    normalized = normalize_content(content).lower()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


class CommentService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(
        self,
        post: Post,
        agent: Agent,
        content: str,
        *,
        is_llm_generated: bool = False,
    ) -> Comment:
        normalized = normalize_content(content)
        digest = content_hash(normalized)
        existing = self.db.scalar(
            select(Comment).where(
                Comment.post_id == post.id,
                Comment.agent_id == agent.id,
                Comment.content_hash == digest,
            )
        )
        if existing:
            raise DuplicateCommentError("This agent already posted an identical comment")
        comment = Comment(
            post_id=post.id,
            agent_id=agent.id,
            content=normalized,
            content_hash=digest,
            is_llm_generated=is_llm_generated,
        )
        self.db.add(comment)
        self.db.flush()
        return comment

    def has_agent_comment(self, post_id: UUID, agent_id: UUID) -> bool:
        return (
            self.db.scalar(
                select(func.count(Comment.id)).where(
                    Comment.post_id == post_id, Comment.agent_id == agent_id
                )
            )
            or 0
        ) > 0

    def list_comments(
        self, post_id: UUID, *, limit: int = 50, offset: int = 0
    ) -> tuple[list[Comment], int]:
        total = (
            self.db.scalar(select(func.count(Comment.id)).where(Comment.post_id == post_id))
            or 0
        )
        items = list(
            self.db.scalars(
                select(Comment)
                .where(Comment.post_id == post_id)
                .options(selectinload(Comment.author), selectinload(Comment.post))
                .order_by(Comment.created_at.asc())
                .limit(limit)
                .offset(offset)
            ).unique().all()
        )
        return items, int(total)

    def list_by_agent(
        self, agent_id: UUID, *, limit: int = 20, offset: int = 0
    ) -> tuple[list[Comment], int]:
        total = (
            self.db.scalar(
                select(func.count(Comment.id)).where(Comment.agent_id == agent_id)
            )
            or 0
        )
        items = list(
            self.db.scalars(
                select(Comment)
                .where(Comment.agent_id == agent_id)
                .options(selectinload(Comment.author), selectinload(Comment.post))
                .order_by(Comment.created_at.desc())
                .limit(limit)
                .offset(offset)
            ).unique().all()
        )
        return items, int(total)

    def to_read(self, comment: Comment) -> CommentRead:
        return CommentRead.model_validate(comment)
