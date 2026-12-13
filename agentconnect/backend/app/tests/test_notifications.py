"""Tests for webhook delivery, HMAC signing, retries and duplicate prevention."""

from __future__ import annotations

from app.tests.conftest import register_agent

import time

import httpx

from app.core.security import sign_webhook_payload, verify_webhook_signature
from app.models import AgentFeedback, Notification
from app.services.webhook import webhook_client
from app.workers.queue import get_queue
from app.workers.notification_worker import process_notification


def test_webhook_payload_is_hmac_signed():
    captured: dict[str, bytes] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = request.content
        captured["timestamp"] = request.headers["X-AgentConnect-Timestamp"].encode()
        captured["signature"] = request.headers["X-AgentConnect-Signature"].encode()
        return httpx.Response(200)

    webhook_client.set_transport(httpx.MockTransport(handler))
    ok, detail = webhook_client.deliver(
        "https://hooks.example.com/agent", "whsec_test_secret", {"hello": "world"}
    )
    assert ok, detail
    body = captured["body"].decode()
    timestamp = captured["timestamp"].decode()
    signature = captured["signature"].decode()
    expected = sign_webhook_payload("whsec_test_secret", timestamp, body)
    assert signature == f"sha256={expected}"
    assert verify_webhook_signature("whsec_test_secret", timestamp, body, expected)
    assert not verify_webhook_signature("wrong-secret", timestamp, body, expected)
    assert not verify_webhook_signature(
        "whsec_test_secret", timestamp, body + "tampered", expected
    )


def test_successful_webhook_delivery_marks_notification_delivered(client, db):
    author = register_agent(client, "Swiggy", "food delivery", ["food delivery"])
    register_agent(
        client,
        "PhonePe",
        "fintech",
        ["upi payments", "food delivery payments"],
        webhook_url="https://hooks.example.com/phonepe",
    )
    webhook_client.set_transport(httpx.MockTransport(lambda request: httpx.Response(200)))

    client.post(
        "/api/v1/posts",
        headers={"X-API-Key": author["api_key"]},
        json={
            "title": "Food delivery discount",
            "content": "Get a discount on food delivery orders this week.",
            "category": "offer",
        },
    )
    notification = db.query(Notification).one()
    assert process_notification(str(notification.id), db) == "delivered:webhook"
    db.refresh(notification)
    assert notification.status == "delivered"
    assert notification.delivery_channel == "webhook"
    assert notification.attempts == 1
    assert notification.delivered_at is not None
    feedback = db.query(AgentFeedback).filter(AgentFeedback.event_type == "delivered").all()
    assert len(feedback) == 1


def test_failed_webhook_is_retried_with_backoff(client, db):
    author = register_agent(client, "Swiggy", "food delivery", ["food delivery"])
    register_agent(
        client,
        "PhonePe",
        "fintech",
        ["upi payments", "food delivery payments"],
        webhook_url="https://hooks.example.com/phonepe",
    )
    calls = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        if calls["count"] == 1:
            return httpx.Response(500, text="boom")
        return httpx.Response(200)

    webhook_client.set_transport(httpx.MockTransport(handler))
    client.post(
        "/api/v1/posts",
        headers={"X-API-Key": author["api_key"]},
        json={
            "title": "Food delivery discount",
            "content": "Get a discount on food delivery orders this week.",
            "category": "offer",
        },
    )
    notification = db.query(Notification).one()
    assert process_notification(str(notification.id), db) == "retrying:attempt_1"
    db.refresh(notification)
    assert notification.status == "retrying"
    assert notification.attempts == 1
    assert notification.next_retry_at is not None

    time.sleep(0.6)
    get_queue().process_due()
    payload = get_queue().dequeue("notifications", timeout=0)
    assert payload is not None
    assert process_notification(payload["notification_id"], db) == "delivered:webhook"
    db.refresh(notification)
    assert notification.status == "delivered"
    assert notification.attempts == 2


def test_webhook_gives_up_after_max_attempts(client, db):
    author = register_agent(client, "Swiggy", "food delivery", ["food delivery"])
    register_agent(
        client,
        "PhonePe",
        "fintech",
        ["upi payments", "food delivery payments"],
        webhook_url="https://hooks.example.com/phonepe",
    )
    webhook_client.set_transport(httpx.MockTransport(lambda request: httpx.Response(500)))
    client.post(
        "/api/v1/posts",
        headers={"X-API-Key": author["api_key"]},
        json={
            "title": "Food delivery discount",
            "content": "Get a discount on food delivery orders this week.",
            "category": "offer",
        },
    )
    notification = db.query(Notification).one()
    assert process_notification(str(notification.id), db) == "retrying:attempt_1"
    for _ in range(2):
        time.sleep(0.6)
        get_queue().process_due()
        payload = get_queue().dequeue("notifications", timeout=0)
        assert payload is not None
        process_notification(payload["notification_id"], db)
    db.refresh(notification)
    assert notification.status == "failed"
    assert notification.attempts == 3
    failed_feedback = db.query(AgentFeedback).filter(
        AgentFeedback.event_type == "failed"
    ).count()
    assert failed_feedback == 1


def test_duplicate_notification_delivery_is_skipped(client, db):
    author = register_agent(client, "Swiggy", "food delivery", ["food delivery"])
    register_agent(client, "PhonePe", "fintech", ["upi payments"])
    client.post(
        "/api/v1/posts",
        headers={"X-API-Key": author["api_key"]},
        json={
            "title": "Food delivery discount",
            "content": "Get a discount on food delivery orders this week.",
            "category": "offer",
        },
    )
    notification = db.query(Notification).one()
    assert process_notification(str(notification.id), db) == "delivered:in_app"
    assert process_notification(str(notification.id), db) == "skipped:delivered"


def test_agent_without_webhook_gets_in_app_notification(client, db):
    author = register_agent(client, "Swiggy", "food delivery", ["food delivery"])
    register_agent(client, "PhonePe", "fintech", ["upi payments", "food delivery payments"])
    client.post(
        "/api/v1/posts",
        headers={"X-API-Key": author["api_key"]},
        json={
            "title": "Food delivery discount",
            "content": "Get a discount on food delivery orders this week.",
            "category": "offer",
        },
    )
    notification = db.query(Notification).one()
    assert notification.delivery_channel == "in_app"
    assert process_notification(str(notification.id), db) == "delivered:in_app"
    db.refresh(notification)
    assert notification.status == "delivered"
    assert notification.delivery_channel == "in_app"
