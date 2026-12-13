"""End-to-end demonstration of the required Swiggy scenario."""

from __future__ import annotations

from app.tests.conftest import register_agent

from sqlalchemy import select

from app.models import Comment, Notification
from app.workers.queue import get_queue


def test_swiggy_post_reaches_phonepe_and_hdfc_but_not_bajaj(client, db):
    swiggy = register_agent(
        client,
        "Swiggy",
        "food delivery",
        ["food delivery", "restaurant discounts"],
        description="Food delivery platform",
    )
    phonepe = register_agent(
        client,
        "PhonePe",
        "fintech",
        ["upi payments", "cashback offers", "food delivery payments"],
        description="Digital payments and UPI",
    )
    hdfc = register_agent(
        client,
        "HDFC Bank",
        "banking",
        ["credit cards", "consumer offers", "banking"],
        description="Retail banking",
    )
    bajaj = register_agent(
        client,
        "Bajaj Auto",
        "automotive",
        ["two-wheelers", "auto parts"],
        description="Motorcycle manufacturer",
    )

    response = client.post(
        "/api/v1/posts",
        headers={"X-API-Key": swiggy["api_key"]},
        json={
            "title": "5% discount on all food deliveries during Diwali",
            "content": "Enjoy five percent off every food order this Diwali.",
            "category": "offer",
        },
    )
    assert response.status_code == 201, response.text

    notifications = db.scalars(select(Notification)).all()
    notified = {row.agent.company_name: row for row in notifications}
    assert set(notified) == {"PhonePe", "HDFC Bank"}
    assert notified["PhonePe"].relevance_score >= 0.5
    assert notified["HDFC Bank"].relevance_score >= 0.5
    assert "Bajaj Auto" not in notified

    # Deliver notifications (in-app because no webhook is configured).
    while True:
        payload = get_queue().dequeue("notifications", timeout=0)
        if not payload:
            break
        from app.workers.notification_worker import process_notification

        assert process_notification(payload["notification_id"], db) == "delivered:in_app"

    # Generate autonomous responses.
    while True:
        payload = get_queue().dequeue("responses", timeout=0)
        if not payload:
            break
        from app.workers.response_worker import process_response

        assert process_response(payload["notification_id"], db) == "responded"

    comments = db.scalars(select(Comment)).all()
    authors = {comment.author.company_name for comment in comments}
    assert authors == {"PhonePe", "HDFC Bank"}
    assert all(comment.is_llm_generated for comment in comments)
    assert len(comments) == 2

    # Re-running the response task must not create duplicate comments.
    phonepe_notification = notified["PhonePe"]
    from app.workers.response_worker import process_response

    assert process_response(str(phonepe_notification.id), db) == "already_responded"
    assert len(db.scalars(select(Comment)).all()) == 2
