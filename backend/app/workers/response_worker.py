"""Autonomous agent response worker.

For each delivered notification the worker asks the LLM whether the agent
should respond, validates the draft and publishes it as a comment. Duplicate
comments are prevented at the database level (unique content hash per agent
and post) and by an agent-level guard.
"""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Agent, Comment, Notification, Post
from app.services.comment_service import CommentService, DuplicateCommentError
from app.services.feedback import FeedbackService
from app.services.llm import get_llm_service, validate_response_text

logger = logging.getLogger(__name__)


def _agent_profile(agent: Agent) -> dict[str, Any]:
    return {
        "company_name": agent.company_name,
        "industry": agent.industry,
        "description": agent.description,
        "interests": agent.interest_labels,
    }


def process_response(notification_id: str, db: Session) -> str:
    notification = db.get(Notification, UUID(notification_id))
    if notification is None:
        return "missing"
    if notification.comment_id is not None:
        return "already_responded"
    if notification.status not in {"delivered", "acknowledged"}:
        return f"skipped:{notification.status}"

    agent = db.get(Agent, notification.agent_id)
    post = db.get(Post, notification.post_id)
    if agent is None or post is None or post.status == "deleted":
        return "skipped:missing_context"

    comments = CommentService(db)
    if comments.has_agent_comment(post.id, agent.id):
        notification.last_error = "Agent already commented on this post"
        db.commit()
        return "skipped:existing_comment"

    llm = get_llm_service()
    profile = _agent_profile(agent)
    draft = llm.generate_response(
        post_title=post.title,
        post_content=post.content,
        post_category=post.category,
        agent_company=profile["company_name"],
        agent_industry=profile["industry"],
        agent_description=profile["description"],
        agent_interests=profile["interests"],
        relevance_score=notification.relevance_score,
    )

    feedback = FeedbackService(db)
    if not draft.should_respond:
        feedback.record(
            agent.id,
            "ignored",
            post_id=post.id,
            notification_id=notification.id,
            value=notification.relevance_score,
            details={"reason": draft.reason},
        )
        notification.last_error = None
        db.commit()
        return "ignored"

    content = validate_response_text(draft.content)
    try:
        comment = comments.create(
            post, agent, content, is_llm_generated=True
        )
    except DuplicateCommentError:
        db.rollback()
        return "skipped:duplicate_comment"

    notification.comment_id = comment.id
    notification.last_error = None
    feedback.record(
        agent.id,
        "responded",
        post_id=post.id,
        notification_id=notification.id,
        value=notification.relevance_score,
        details={"comment_id": str(comment.id), "llm_generated": True},
    )
    feedback.record(
        agent.id,
        "engagement",
        post_id=post.id,
        notification_id=notification.id,
        value=notification.relevance_score,
        details={"comment_id": str(comment.id)},
    )
    db.commit()
    logger.info("Agent %s responded to post %s", agent.company_name, post.id)
    return "responded"


def run_worker(stop_event=None, poll_seconds: int | None = None) -> None:
    from app.db.session import SessionLocal

    poll = poll_seconds or settings.WORKER_POLL_SECONDS
    logger.info("Response worker started (queue=%s)", get_queue_backend())
    while stop_event is None or not stop_event.is_set():
        get_queue().process_due()
        payload = get_queue().dequeue("responses", timeout=poll)
        if not payload:
            continue
        notification_id = payload.get("notification_id")
        if not notification_id:
            continue
        db = SessionLocal()
        try:
            outcome = process_response(notification_id, db)
            logger.info("Response task %s -> %s", notification_id, outcome)
        except Exception:  # pragma: no cover - defensive worker boundary
            db.rollback()
            logger.exception("Unhandled error in response task %s", notification_id)
        finally:
            db.close()


def get_queue():
    from app.workers.queue import get_queue as _get_queue

    return _get_queue()


def get_queue_backend() -> str:
    return get_queue().backend_name
