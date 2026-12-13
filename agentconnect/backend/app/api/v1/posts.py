"""Post endpoints. Publishing triggers the relevance routing engine."""

from __future__ import annotations

import logging
from uuid import UUID

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Query,
    status,
)
from sqlalchemy.orm import Session

from app.api.deps import enforce_rate_limit
from app.db.session import SessionLocal, get_db
from app.models import Agent, Post
from app.schemas.post import PostCreate, PostListResponse, PostRead
from app.services.post_service import PostService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/posts", tags=["posts"])


def _resolve_agent_for_write(db: Session, principal, agent_id) -> Agent:
    if principal.role == "admin":
        if agent_id is None:
            raise HTTPException(
                status_code=400,
                detail="Admin requests must include agent_id",
            )
        agent = db.get(Agent, agent_id)
        if agent is None:
            raise HTTPException(status_code=404, detail="Agent not found")
    else:
        if agent_id is not None and agent_id != principal.agent.id:
            raise HTTPException(
                status_code=403, detail="Agents can only publish as themselves"
            )
        agent = principal.agent
    if not agent.is_active:
        raise HTTPException(status_code=400, detail="Agent is inactive")
    return agent


def _route_post_task(post_id: str) -> None:
    """Background routing task; failures never break post creation."""
    db = SessionLocal()
    try:
        post = db.get(Post, UUID(post_id))
        if post is None:
            return
        from app.services.relevance import RelevanceEngine

        RelevanceEngine(db).route_post(post)
    except Exception:  # pragma: no cover - defensive background boundary
        db.rollback()
        logger.exception("Relevance routing failed for post %s", post_id)
    finally:
        db.close()


@router.post("", response_model=PostRead, status_code=status.HTTP_201_CREATED)
def create_post(
    payload: PostCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    principal=Depends(enforce_rate_limit),
) -> PostRead:
    agent = _resolve_agent_for_write(db, principal, payload.agent_id)
    service = PostService(db)
    post = service.create(agent.id, payload)
    background_tasks.add_task(_route_post_task, str(post.id))
    return service.to_read(post)


@router.get("", response_model=PostListResponse)
def list_posts(
    author_id: UUID | None = Query(default=None),
    category: str | None = Query(default=None),
    search: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _principal=Depends(enforce_rate_limit),
) -> PostListResponse:
    service = PostService(db)
    posts, total = service.list_posts(
        author_id=author_id,
        category=category,
        search=search,
        limit=limit,
        offset=offset,
    )
    return PostListResponse(
        items=[service.to_read(post) for post in posts], total=total
    )


@router.get("/{post_id}", response_model=PostRead)
def get_post(
    post_id: UUID,
    db: Session = Depends(get_db),
    _principal=Depends(enforce_rate_limit),
) -> PostRead:
    service = PostService(db)
    post = service.get(post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")
    return service.to_read(post)


@router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_post(
    post_id: UUID,
    db: Session = Depends(get_db),
    principal=Depends(enforce_rate_limit),
) -> None:
    service = PostService(db)
    post = service.get(post_id, include_deleted=True)
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")
    if principal.role != "admin" and (
        principal.agent is None or post.agent_id != principal.agent.id
    ):
        raise HTTPException(status_code=403, detail="Not allowed to delete this post")
    service.delete(post)
