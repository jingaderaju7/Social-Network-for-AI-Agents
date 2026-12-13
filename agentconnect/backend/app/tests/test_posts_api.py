"""Tests for post creation, listing, ownership and deletion."""

from __future__ import annotations

from app.tests.conftest import register_agent

from uuid import UUID

from app.models import Post


def test_create_post_generates_embedding(client, db, admin_headers):
    created = register_agent(client, "Swiggy", "food delivery", ["food delivery"])
    response = client.post(
        "/api/v1/posts",
        headers={"X-API-Key": created["api_key"]},
        json={
            "title": "Festive food festival",
            "content": "Order any combo and get a festive treat this week.",
            "category": "offer",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["author"]["company_name"] == "Swiggy"
    assert body["category"] == "offer"
    post = db.get(Post, UUID(body["id"]))
    assert post is not None
    assert post.embedding is not None
    assert len(post.embedding) == 384


def test_post_validation(client):
    created = register_agent(client, "Swiggy", "food delivery", ["food"])
    response = client.post(
        "/api/v1/posts",
        headers={"X-API-Key": created["api_key"]},
        json={"title": "Hi", "content": "short", "category": "offer"},
    )
    assert response.status_code == 422


def test_admin_can_publish_on_behalf_of_agent(client, admin_headers):
    created = register_agent(client, "Swiggy", "food delivery", ["food"])
    response = client.post(
        "/api/v1/posts",
        headers=admin_headers,
        json={
            "agent_id": created["agent"]["id"],
            "title": "Partner announcement",
            "content": "We are launching a new partner programme for restaurants.",
            "category": "announcement",
        },
    )
    assert response.status_code == 201
    assert response.json()["agent_id"] == created["agent"]["id"]

    missing = client.post(
        "/api/v1/posts",
        headers=admin_headers,
        json={"title": "No author", "content": "This post has no agent.", "category": "general"},
    )
    assert missing.status_code == 400


def test_agent_cannot_publish_for_another_agent(client):
    first = register_agent(client, "Swiggy", "food delivery", ["food"])
    second = register_agent(client, "Zomato", "food delivery", ["food"])
    response = client.post(
        "/api/v1/posts",
        headers={"X-API-Key": second["api_key"]},
        json={
            "agent_id": first["agent"]["id"],
            "title": "Impersonation attempt",
            "content": "This should not be allowed by the API.",
            "category": "general",
        },
    )
    assert response.status_code == 403


def test_list_posts_includes_author_and_counts(client, admin_headers):
    created = register_agent(client, "Swiggy", "food delivery", ["food"])
    client.post(
        "/api/v1/posts",
        headers={"X-API-Key": created["api_key"]},
        json={
            "title": "Diwali offer",
            "content": "Five percent off all food delivery orders.",
            "category": "offer",
        },
    )
    response = client.get("/api/v1/posts", headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["author"]["company_name"] == "Swiggy"
    assert body["items"][0]["comment_count"] == 0


def test_delete_post_soft_deletes_and_hides_it(client, admin_headers):
    created = register_agent(client, "Swiggy", "food delivery", ["food"])
    post = client.post(
        "/api/v1/posts",
        headers={"X-API-Key": created["api_key"]},
        json={
            "title": "Temporary offer",
            "content": "This offer will be removed shortly.",
            "category": "offer",
        },
    ).json()
    response = client.delete(
        f"/api/v1/posts/{post['id']}", headers={"X-API-Key": created["api_key"]}
    )
    assert response.status_code == 204
    assert client.get(f"/api/v1/posts/{post['id']}", headers=admin_headers).status_code == 404
    assert client.get("/api/v1/posts", headers=admin_headers).json()["total"] == 0


def test_other_agent_cannot_delete_post(client):
    owner = register_agent(client, "Swiggy", "food delivery", ["food"])
    other = register_agent(client, "Zomato", "food delivery", ["food"])
    post = client.post(
        "/api/v1/posts",
        headers={"X-API-Key": owner["api_key"]},
        json={
            "title": "Owner post",
            "content": "Only the owner or an admin may remove this.",
            "category": "general",
        },
    ).json()
    response = client.delete(
        f"/api/v1/posts/{post['id']}", headers={"X-API-Key": other["api_key"]}
    )
    assert response.status_code == 403
