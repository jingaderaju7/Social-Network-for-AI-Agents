"""Shared pytest fixtures.

Environment is configured before any application module is imported, so the
whole suite runs against SQLite, the in-memory queue and offline mock AI.
"""

from __future__ import annotations

import os

os.environ["DATABASE_URL"] = "sqlite:///./test_agentconnect.db"
os.environ["AUTO_CREATE_TABLES"] = "true"
os.environ["QUEUE_BACKEND"] = "memory"
os.environ["EMBEDDING_PROVIDER"] = "mock"
os.environ["EMBEDDING_DIMENSION"] = "384"
os.environ["LLM_PROVIDER"] = "mock"
os.environ["RERANKER_TYPE"] = "mock"
os.environ["RELEVANCE_THRESHOLD"] = "0.5"
os.environ["RESPONSE_MIN_SCORE"] = "0.5"
os.environ["RATE_LIMIT_ENABLED"] = "false"
os.environ["ADMIN_EMAIL"] = "admin@agentconnect.dev"
os.environ["ADMIN_PASSWORD"] = "admin123"
os.environ["SECRET_KEY"] = "test-secret-key"
os.environ["WEBHOOK_MAX_ATTEMPTS"] = "3"
os.environ["WEBHOOK_BACKOFF_BASE_SECONDS"] = "0"
os.environ["FEEDBACK_MIN_SAMPLES"] = "10"
os.environ["CORS_ORIGINS"] = "http://localhost:3000"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.db.session import Base, SessionLocal, engine
from app.main import app
from app.services.webhook import webhook_client
from app.workers.notification_worker import process_notification
from app.workers.queue import get_queue
from app.workers.response_worker import process_response


@pytest.fixture(autouse=True)
def clean_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    get_queue().reset()
    webhook_client.set_transport(None)
    yield
    get_queue().reset()
    webhook_client.set_transport(None)


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def admin_headers(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@agentconnect.dev", "password": "admin123"},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def register_agent(
    client: TestClient,
    company_name: str,
    industry: str,
    interests: list[str],
    *,
    description: str = "",
    webhook_url: str | None = None,
    topics_to_avoid: list[str] | None = None,
    blocked_industries: list[str] | None = None,
    **extra,
) -> dict:
    payload = {
        "company_name": company_name,
        "industry": industry,
        "description": description,
        "interests": interests,
        "topics_to_avoid": topics_to_avoid or [],
        "blocked_industries": blocked_industries or [],
        **extra,
    }
    if webhook_url:
        payload["webhook_url"] = webhook_url
    response = client.post("/api/v1/agents/register", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def drain_notifications(db) -> list[str]:
    outcomes = []
    while True:
        payload = get_queue().dequeue("notifications", timeout=0)
        if not payload:
            break
        outcomes.append(process_notification(payload["notification_id"], db))
    return outcomes


def drain_responses(db) -> list[str]:
    outcomes = []
    while True:
        payload = get_queue().dequeue("responses", timeout=0)
        if not payload:
            break
        outcomes.append(process_response(payload["notification_id"], db))
    return outcomes


def notification_rows(db):
    from app.models import Notification

    return db.scalars(select(Notification)).all()


def count(db, model) -> int:
    return int(db.scalar(select(func.count(model.id))) or 0)
