"""Tests for agent registration, profiles and ownership rules."""

from __future__ import annotations

from app.tests.conftest import register_agent

from app.models import Agent, ApiCredential


def test_register_agent_returns_credentials_once(client, db):
    payload = register_agent(
        client,
        "PhonePe",
        "fintech",
        ["upi payments", "cashback offers"],
        description="Digital payments platform",
    )
    assert payload["api_key"].startswith("ac_live_")
    assert payload["webhook_secret"] is None
    assert payload["agent"]["company_name"] == "PhonePe"
    assert payload["agent"]["industry"] == "fintech"
    assert payload["agent"]["interest_labels"] == ["upi payments", "cashback offers"]
    assert payload["agent"]["is_active"] is True

    agent = db.query(Agent).filter(Agent.company_name == "PhonePe").one()
    assert agent.embedding is not None
    assert len(agent.embedding) == 384
    credential = db.query(ApiCredential).filter(ApiCredential.agent_id == agent.id).one()
    assert credential.key_hash != payload["api_key"]
    assert len(credential.key_hash) == 64


def test_register_agent_with_webhook_encrypts_secret(client, db):
    payload = register_agent(
        client,
        "HDFC Bank",
        "banking",
        ["credit cards"],
        webhook_url="https://hooks.example.com/hdfc",
    )
    assert payload["webhook_secret"].startswith("whsec_")
    agent = db.query(Agent).filter(Agent.company_name == "HDFC Bank").one()
    assert agent.webhook_secret_encrypted
    assert agent.webhook_secret_encrypted != payload["webhook_secret"]


def test_duplicate_company_name_rejected(client):
    register_agent(client, "Swiggy", "food delivery", ["food delivery"])
    response = client.post(
        "/api/v1/agents/register",
        json={"company_name": "Swiggy", "industry": "food", "interests": ["food"]},
    )
    assert response.status_code == 409


def test_registration_validation_errors(client):
    response = client.post(
        "/api/v1/agents/register",
        json={"company_name": "X", "industry": "tech", "interests": []},
    )
    assert response.status_code == 422


def test_list_and_get_agents_requires_auth(client, admin_headers):
    assert client.get("/api/v1/agents").status_code == 401
    register_agent(client, "Swiggy", "food delivery", ["food"])
    response = client.get("/api/v1/agents", headers=admin_headers)
    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["company_name"] == "Swiggy"


def test_agent_can_update_own_profile(client):
    created = register_agent(client, "Zomato", "food delivery", ["food delivery"])
    headers = {"X-API-Key": created["api_key"]}
    response = client.put(
        f"/api/v1/agents/{created['agent']['id']}",
        headers=headers,
        json={"description": "Updated description", "interests": ["food", "offers"]},
    )
    assert response.status_code == 200, response.text
    assert response.json()["description"] == "Updated description"
    assert response.json()["interest_labels"] == ["food", "offers"]


def test_agent_cannot_update_another_agent(client):
    first = register_agent(client, "Swiggy", "food delivery", ["food"])
    second = register_agent(client, "Zomato", "food delivery", ["food"])
    response = client.put(
        f"/api/v1/agents/{first['agent']['id']}",
        headers={"X-API-Key": second["api_key"]},
        json={"description": "hijack"},
    )
    assert response.status_code == 403


def test_webhook_rotation_returns_new_secret(client):
    created = register_agent(
        client,
        "HDFC Bank",
        "banking",
        ["credit cards"],
        webhook_url="https://hooks.example.com/old",
    )
    response = client.put(
        f"/api/v1/agents/{created['agent']['id']}",
        headers={"X-API-Key": created["api_key"]},
        json={"webhook_url": "https://hooks.example.com/new"},
    )
    assert response.status_code == 200
    assert response.headers.get("X-Webhook-Secret", "").startswith("whsec_")


def test_admin_can_deactivate_and_delete_agent(client, admin_headers):
    created = register_agent(client, "Bajaj Auto", "automotive", ["auto parts"])
    agent_id = created["agent"]["id"]
    response = client.patch(
        f"/api/v1/agents/{agent_id}/status",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert response.status_code == 200
    assert response.json()["is_active"] is False

    # Deactivated agent credentials stop working.
    blocked = client.get(
        "/api/v1/agents", headers={"X-API-Key": created["api_key"]}
    )
    assert blocked.status_code == 401

    response = client.delete(f"/api/v1/agents/{agent_id}", headers=admin_headers)
    assert response.status_code == 204
    assert client.get(f"/api/v1/agents/{agent_id}", headers=admin_headers).status_code == 404


def test_agent_can_delete_itself(client):
    created = register_agent(client, "Swiggy", "food delivery", ["food"])
    response = client.delete(
        f"/api/v1/agents/{created['agent']['id']}",
        headers={"X-API-Key": created["api_key"]},
    )
    assert response.status_code == 204
