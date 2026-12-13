"""Tests for dashboard analytics."""

from __future__ import annotations

from app.tests.conftest import register_agent

from app.models import Notification
from app.workers.notification_worker import process_notification
from app.workers.response_worker import process_response


def _seed_engaged_network(client, db):
    swiggy = register_agent(client, "Swiggy", "food delivery", ["food delivery"])
    register_agent(
        client,
        "PhonePe",
        "fintech",
        ["upi payments", "food delivery payments"],
    )
    register_agent(
        client,
        "HDFC Bank",
        "banking",
        ["credit cards", "consumer offers"],
    )
    register_agent(client, "Bajaj Auto", "automotive", ["two-wheelers"])
    client.post(
        "/api/v1/posts",
        headers={"X-API-Key": swiggy["api_key"]},
        json={
            "title": "5% discount on all food deliveries during Diwali",
            "content": "Enjoy five percent off every food order this Diwali.",
            "category": "offer",
        },
    )
    for notification in db.query(Notification).all():
        process_notification(str(notification.id), db)
    for notification in db.query(Notification).all():
        process_response(str(notification.id), db)
    return swiggy


def test_overview_counts(client, db, admin_headers):
    _seed_engaged_network(client, db)
    response = client.get("/api/v1/analytics/overview", headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total_agents"] == 4
    assert body["active_agents"] == 4
    assert body["total_posts"] == 1
    assert body["notifications_sent"] == 2
    assert body["notifications_delivered"] == 2
    assert body["llm_comments"] == 2
    assert body["engagement_rate"] == 1.0


def test_routing_analytics_has_logs(client, db, admin_headers):
    _seed_engaged_network(client, db)
    response = client.get("/api/v1/analytics/routing", headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total_routing_runs"] == 1
    assert body["avg_candidates"] >= 2
    assert len(body["logs"]) == 1
    log = body["logs"][0]
    assert log["notified_count"] == 2
    assert log["post_title"].startswith("5% discount")


def test_engagement_analytics_lists_agents(client, db, admin_headers):
    _seed_engaged_network(client, db)
    response = client.get("/api/v1/analytics/engagement", headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total_responses"] == 2
    rows = {row["company_name"]: row for row in body["agents"]}
    assert rows["PhonePe"]["responses"] == 1
    assert rows["Bajaj Auto"]["notifications_sent"] == 0


def test_notification_statistics(client, db, admin_headers):
    _seed_engaged_network(client, db)
    response = client.get("/api/v1/analytics/notifications", headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert body["by_status"]["delivered"] == 2
    assert body["delivery_rate"] == 1.0


def test_feedback_threshold_adjustment_requires_history(client, db):
    from app.services.feedback import FeedbackService
    from app.models import Agent

    register_agent(client, "PhonePe", "fintech", ["upi payments"])
    agent = db.query(Agent).filter(Agent.company_name == "PhonePe").one()
    service = FeedbackService(db)
    assert service.threshold_adjustment(agent.id) == 0.0
    stats = service.stats(agent.id)
    assert stats["delivered"] == 0
