"""Post lifecycle: creation, embedding generation, listing and deletion."""

from __future__ import annotations

import logging
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models import Comment, Notification, Post
from app.schemas.post import PostCreate, PostRead, PostUpdate
from app.services.embedding import get_embedding_service

logger = logging.getLogger(__name__)


class PostServiceError(Exception):
    """Domain error that maps to a 4xx HTTP response."""


class PostService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.embeddings = get_embedding_service()

    def create(self, agent_id: UUID, payload: PostCreate) -> Post:
        post = Post(
            agent_id=agent_id,
            title=payload.title.strip(),
            content=payload.content.strip(),
            category=payload.category,
            expires_at=payload.expires_at,
            status="published",
        )
        post.embedding = self.embeddings.embed(
            f"{post.title} {post.content} category {post.category}"
        )
        self.db.add(post)
        self.db.commit()
        self.db.refresh(post)
        logger.info("Published post %s by agent %s", post.id, agent_id)
        return post

    def update(self, post: Post, payload: PostUpdate) -> Post:
        data = payload.model_dump(exclude_unset=True)
        for field, value in data.items():
            setattr(post, field, value)
        if any(field in data for field in ("title", "content", "category")):
            post.embedding = self.embeddings.embed(
                f"{post.title} {post.content} category {post.category}"
            )
        self.db.commit()
        self.db.refresh(post)
        return post

    def delete(self, post: Post) -> None:
        """Soft delete: keeps routing history and analytics intact."""
        post.status = "deleted"
        self.db.commit()

    def get(self, post_id: UUID, include_deleted: bool = False) -> Post | None:
        query = (
            select(Post)
            .where(Post.id == post_id)
            .options(selectinload(Post.author), selectinload(Post.comments))
        )
        if not include_deleted:
            query = query.where(Post.status != "deleted")
        return self.db.scalars(query).first()

    def list_posts(
        self,
        *,
        author_id: UUID | None = None,
        category: str | None = None,
        search: str | None = None,
        include_deleted: bool = False,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Post], int]:
        query = (
            select(Post)
            .options(
                selectinload(Post.author),
                selectinload(Post.comments),
                selectinload(Post.notifications),
            )
        )
        count_query = select(func.count(Post.id))
        if not include_deleted:
            query = query.where(Post.status != "deleted")
            count_query = count_query.where(Post.status != "deleted")
        if author_id:
            query = query.where(Post.agent_id == author_id)
            count_query = count_query.where(Post.agent_id == author_id)
        if category:
            query = query.where(Post.category == category)
            count_query = count_query.where(Post.category == category)
        if search:
            pattern = f"%{search}%"
            clause = or_(Post.title.ilike(pattern), Post.content.ilike(pattern))
            query = query.where(clause)
            count_query = count_query.where(clause)
        total = self.db.scalar(count_query) or 0
        items = list(
            self.db.scalars(
                query.order_by(Post.created_at.desc()).limit(limit).offset(offset)
            ).unique().all()
        )
        return items, total

    def to_read(self, post: Post) -> PostRead:
        return PostRead.model_validate(post)
