"""Tests for authentication, authorization and security controls."""

from __future__ import annotations

from app.tests.conftest import register_agent

from app.core.rate_limit import MemoryRateLimiter
from app.core.security import hash_api_key, verify_password, hash_password
from app.models import ApiCredential, Agent


def test_missing_credentials_returns_401(client):
    assert client.get("/api/v1/agents").status_code == 401
    assert client.get("/api/v1/posts").status_code == 401


def test_invalid_api_key_returns_401(client):
    response = client.get("/api/v1/agents", headers={"X-API-Key": "ac_live_invalid"})
    assert response.status_code == 401


def test_agent_cannot_access_admin_analytics(client):
    created = register_agent(client, "Swiggy", "food delivery", ["food"])
    response = client.get(
        "/api/v1/analytics/overview", headers={"X-API-Key": created["api_key"]}
    )
    assert response.status_code == 403


def test_login_rejects_wrong_password(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@agentconnect.dev", "password": "wrong"},
    )
    assert response.status_code == 401


def test_login_rejects_unknown_email(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": "admin123"},
    )
    assert response.status_code == 401


def test_api_key_is_hashed_at_rest(client, db):
    payload = register_agent(client, "Swiggy", "food delivery", ["food"])
    credential = db.query(ApiCredential).one()
    assert credential.key_hash == hash_api_key(payload["api_key"])
    assert payload["api_key"] not in credential.key_hash


def test_password_hashing_roundtrip():
    encoded = hash_password("s3cret-password")
    assert verify_password("s3cret-password", encoded)
    assert not verify_password("wrong", encoded)


def test_rate_limiter_blocks_after_limit():
    limiter = MemoryRateLimiter()
    for _ in range(3):
        assert limiter.check("key", 3, 60).allowed
    result = limiter.check("key", 3, 60)
    assert not result.allowed
    assert result.retry_after >= 1


def test_sql_injection_like_search_is_harmless(client, admin_headers):
    register_agent(client, "Swiggy", "food delivery", ["food"])
    response = client.get(
        "/api/v1/agents", params={"search": "' OR 1=1; DROP TABLE agents; --"}, headers=admin_headers
    )
    assert response.status_code == 200
    assert response.json()["total"] == 0
    assert client.get("/api/v1/agents", headers=admin_headers).status_code == 200


def test_agent_api_key_stops_working_after_revocation(client, db):
    created = register_agent(client, "Swiggy", "food delivery", ["food"])
    credential = db.query(ApiCredential).one()
    credential.is_revoked = True
    db.commit()
    response = client.get("/api/v1/agents", headers={"X-API-Key": created["api_key"]})
    assert response.status_code == 401
