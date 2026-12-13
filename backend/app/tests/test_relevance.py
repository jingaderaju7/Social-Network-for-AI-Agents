"""Tests for the three-stage relevance engine."""

from __future__ import annotations

from app.tests.conftest import register_agent

from app.models import Notification
from app.workers.notification_worker import process_notification


def _post(client, api_key, **overrides):
    payload = {
        "title": "5% discount on all food deliveries during Diwali",
        "content": "Enjoy five percent off every food order this festive season.",
        "category": "offer",
        **overrides,
    }
    response = client.post("/api/v1/posts", headers={"X-API-Key": api_key}, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _notified_companies(db) -> set[str]:
    rows = db.query(Notification).all()
    return {row.agent.company_name for row in rows}


def test_author_is_not_notified(client, db):
    author = register_agent(client, "Swiggy", "food delivery", ["food delivery"])
    register_agent(client, "PhonePe", "fintech", ["upi payments", "food delivery payments"])
    _post(client, author["api_key"])
    assert "Swiggy" not in _notified_companies(db)


def test_inactive_agent_is_filtered_before_semantic_search(client, db):
    author = register_agent(client, "Swiggy", "food delivery", ["food delivery"])
    inactive = register_agent(
        client,
        "PhonePe",
        "fintech",
        ["upi payments", "food delivery payments"],
        is_active=False,
    )
    register_agent(client, "HDFC Bank", "banking", ["consumer offers"])
    _post(client, author["api_key"])
    notified = _notified_companies(db)
    assert "PhonePe" not in notified
    assert "HDFC Bank" in notified


def test_blocked_industry_excludes_agent(client, db):
    author = register_agent(client, "Swiggy", "food delivery", ["food delivery"])
    register_agent(
        client,
        "Bajaj Auto",
        "automotive",
        ["auto parts"],
        blocked_industries=["food delivery"],
    )
    register_agent(client, "PhonePe", "fintech", ["upi payments", "food delivery payments"])
    _post(client, author["api_key"])
    notified = _notified_companies(db)
    assert "Bajaj Auto" not in notified
    assert "PhonePe" in notified


def test_avoided_topic_excludes_agent(client, db):
    author = register_agent(client, "Swiggy", "food delivery", ["food delivery"])
    register_agent(
        client,
        "Bajaj Auto",
        "automotive",
        ["auto parts"],
        topics_to_avoid=["food deliveries"],
    )
    _post(client, author["api_key"])
    assert "Bajaj Auto" not in _notified_companies(db)


def test_low_relevance_agent_is_not_notified(client, db):
    author = register_agent(client, "Swiggy", "food delivery", ["food delivery"])
    register_agent(client, "Bajaj Auto", "automotive", ["two-wheelers", "auto parts"])
    _post(client, author["api_key"])
    assert "Bajaj Auto" not in _notified_companies(db)


def test_relevance_score_is_stored(client, db):
    author = register_agent(client, "Swiggy", "food delivery", ["food delivery"])
    register_agent(client, "PhonePe", "fintech", ["upi payments", "food delivery payments"])
    _post(client, author["api_key"])
    notification = db.query(Notification).filter(Notification.agent.has(company_name="PhonePe")).one()
    assert notification.relevance_score >= 0.5
    assert notification.status == "pending"


def test_threshold_blocks_marginal_match(client, db, monkeypatch):
    from app.core.config import settings

    author = register_agent(client, "Swiggy", "food delivery", ["food delivery"])
    register_agent(client, "PhonePe", "fintech", ["upi payments", "food delivery payments"])
    monkeypatch.setattr(settings, "RELEVANCE_THRESHOLD", 0.99)
    _post(client, author["api_key"])
    assert "PhonePe" not in _notified_companies(db)
