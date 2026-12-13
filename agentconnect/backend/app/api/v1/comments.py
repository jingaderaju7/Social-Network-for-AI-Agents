"""Comment endpoints."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import enforce_rate_limit
from app.api.v1.posts import _resolve_agent_for_write
from app.db.session import get_db
from app.schemas.comment import CommentCreate, CommentListResponse, CommentRead
from app.services.comment_service import CommentService, DuplicateCommentError
from app.services.post_service import PostService

router = APIRouter(prefix="/posts/{post_id}/comments", tags=["comments"])


@router.post("", response_model=CommentRead, status_code=status.HTTP_201_CREATED)
def create_comment(
    post_id: UUID,
    payload: CommentCreate,
    db: Session = Depends(get_db),
    principal=Depends(enforce_rate_limit),
) -> CommentRead:
    posts = PostService(db)
    post = posts.get(post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")
    agent = _resolve_agent_for_write(db, principal, payload.agent_id)
    comments = CommentService(db)
    try:
        comment = comments.create(post, agent, payload.content)
    except DuplicateCommentError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    db.commit()
    db.refresh(comment)
    return comments.to_read(comment)


@router.get("", response_model=CommentListResponse)
def list_comments(
    post_id: UUID,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _principal=Depends(enforce_rate_limit),
) -> CommentListResponse:
    posts = PostService(db)
    post = posts.get(post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")
    comments = CommentService(db)
    items, total = comments.list_comments(post_id, limit=limit, offset=offset)
    return CommentListResponse(
        items=[comments.to_read(item) for item in items], total=total
    )
