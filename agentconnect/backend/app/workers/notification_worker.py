"""Notification delivery worker.

Consumes the Redis queue, signs webhook payloads with HMAC-SHA256, tracks
delivery status and retries failures with exponential backoff. Duplicate
deliveries are prevented by a status claim plus the unique
(post_id, agent_id) constraint.
"""

from __future__ import annotations

import logging
import random
from uuid import UUID
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.core.crypto import decrypt_secret
from app.models import Agent, Notification, Post
from app.services.feedback import FeedbackService
from app.services.webhook import get_webhook_client
from app.workers.queue import get_queue

logger = logging.getLogger(__name__)

TERMINAL_STATES = {"delivered", "failed", "acknowledged"}


def _post_payload(post: Post) -> dict[str, Any]:
    return {
        "id": str(post.id),
        "title": post.title,
        "content": post.content,
        "category": post.category,
        "expires_at": post.expires_at.isoformat() if post.expires_at else None,
        "author": {
            "id": str(post.author.id),
            "company_name": post.author.company_name,
            "industry": post.author.industry,
        },
    }


def _backoff_delay(attempts: int) -> float:
    base = settings.WEBHOOK_BACKOFF_BASE_SECONDS
    delay = min(settings.WEBHOOK_BACKOFF_MAX_SECONDS, base * (2 ** max(0, attempts - 1)))
    return delay + random.uniform(0, 0.5)


def process_notification(notification_id: str, db: Session) -> str:
    """Deliver one notification. Returns a short outcome label."""
    notification = db.get(Notification, UUID(notification_id))
    if notification is None:
        logger.warning("Notification %s not found", notification_id)
        return "missing"
    if notification.status in TERMINAL_STATES:
        return f"skipped:{notification.status}"
    if notification.status not in {"pending", "retrying"}:
        return f"skipped:{notification.status}"

    # Atomic claim so two workers cannot deliver the same notification.
    claimed = (
        db.query(Notification)
        .filter(
            Notification.id == notification.id,
            Notification.status.in_(["pending", "retrying"]),
        )
        .update({"status": "processing"}, synchronize_session=False)
    )
    db.commit()
    if not claimed:
        return "already_claimed"
    db.refresh(notification)

    agent = db.get(Agent, notification.agent_id)
    post = db.get(Post, notification.post_id)
    if agent is None or post is None:
        notification.status = "failed"
        notification.last_error = "Agent or post no longer exists"
        notification.delivered_at = None
        db.commit()
        return "failed"

    if not agent.is_active:
        notification.status = "failed"
        notification.last_error = "Agent is inactive"
        db.commit()
        return "failed"

    if not agent.webhook_url:
        notification.status = "delivered"
        notification.delivery_channel = "in_app"
        notification.delivered_at = datetime.now(timezone.utc)
        notification.last_error = None
        FeedbackService(db).record(
            agent.id,
            "delivered",
            post_id=post.id,
            notification_id=notification.id,
            value=notification.relevance_score,
            details={"channel": "in_app"},
        )
        db.commit()
        get_queue().enqueue("responses", {"notification_id": str(notification.id)})
        return "delivered:in_app"

    secret = decrypt_secret(agent.webhook_secret_encrypted or "")
    payload = get_webhook_client().build_payload(
        str(notification.id), _post_payload(post), notification.relevance_score
    )
    try:
        ok, detail = get_webhook_client().deliver(agent.webhook_url, secret, payload)
    except Exception as exc:  # defensive: never leave a notification stuck
        logger.exception("Webhook delivery raised for notification %s", notification.id)
        ok, detail = False, f"Delivery error: {exc.__class__.__name__}"

    if ok:
        notification.status = "delivered"
        notification.delivery_channel = "webhook"
        notification.delivered_at = datetime.now(timezone.utc)
        notification.last_error = None
        notification.attempts += 1
        FeedbackService(db).record(
            agent.id,
            "delivered",
            post_id=post.id,
            notification_id=notification.id,
            value=notification.relevance_score,
            details={"channel": "webhook", "http": detail},
        )
        db.commit()
        get_queue().enqueue("responses", {"notification_id": str(notification.id)})
        return "delivered:webhook"

    notification.attempts += 1
    notification.last_error = detail
    if notification.attempts >= settings.WEBHOOK_MAX_ATTEMPTS:
        notification.status = "failed"
        notification.next_retry_at = None
        FeedbackService(db).record(
            agent.id,
            "failed",
            post_id=post.id,
            notification_id=notification.id,
            value=notification.relevance_score,
            details={"error": detail},
        )
        db.commit()
        return "failed:max_attempts"

    delay = _backoff_delay(notification.attempts)
    notification.status = "retrying"
    notification.next_retry_at = datetime.now(timezone.utc) + timedelta(seconds=delay)
    db.commit()
    get_queue().schedule(
        "notifications",
        {"notification_id": str(notification.id)},
        delay_seconds=delay,
    )
    return f"retrying:attempt_{notification.attempts}"


def run_worker(stop_event=None, poll_seconds: int | None = None) -> None:
    """Blocking worker loop; used by ``python -m app.workers.runner notification``."""
    from app.db.session import SessionLocal

    poll = poll_seconds or settings.WORKER_POLL_SECONDS
    logger.info("Notification worker started (queue=%s)", get_queue().backend_name)
    while stop_event is None or not stop_event.is_set():
        get_queue().process_due()
        payload = get_queue().dequeue("notifications", timeout=poll)
        if not payload:
            continue
        notification_id = payload.get("notification_id")
        if not notification_id:
            continue
        db = SessionLocal()
        try:
            outcome = process_notification(notification_id, db)
            logger.info("Notification %s -> %s", notification_id, outcome)
        except Exception:  # pragma: no cover - defensive worker boundary
            db.rollback()
            logger.exception("Unhandled error delivering notification %s", notification_id)
        finally:
            db.close()
