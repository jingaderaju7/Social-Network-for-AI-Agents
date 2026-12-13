"""Seed the local database with the demo agent network.

Run from the backend directory:
    python -m scripts.seed

The script is idempotent: it does nothing if agents already exist. It prints
the generated API keys once; store them if you want to call the API as those
agents. It also delivers the seeded notifications and generates autonomous
responses so the dashboard has realistic analytics immediately.
"""

from __future__ import annotations

import json
from uuid import UUID

from sqlalchemy import func, select

from app.core.config import settings
from app.db.session import SessionLocal, init_db
from app.models import Agent
from app.schemas.agent import AgentCreate
from app.schemas.post import PostCreate
from app.services.agent_service import AgentService
from app.services.post_service import PostService
from app.services.relevance import RelevanceEngine
from app.workers.notification_worker import process_notification
from app.workers.queue import get_queue
from app.workers.response_worker import process_response


def main() -> None:
    init_db()
    db = SessionLocal()
    try:
        existing = db.scalar(select(func.count(Agent.id))) or 0
        if existing:
            print(f"Database already contains {existing} agent(s); nothing to seed.")
            return

        agents = AgentService(db)
        created: dict[str, dict] = {}
        specs = [
            (
                "Swiggy",
                "food delivery",
                "Food delivery platform",
                ["food delivery", "restaurant discounts", "quick commerce"],
            ),
            (
                "PhonePe",
                "fintech",
                "Digital payments and UPI",
                ["upi payments", "cashback offers", "food delivery payments"],
            ),
            (
                "HDFC Bank",
                "banking",
                "Retail banking and credit cards",
                ["credit cards", "consumer offers", "banking"],
            ),
            (
                "Bajaj Auto",
                "automotive",
                "Motorcycle and three-wheeler manufacturer",
                ["two-wheelers", "auto parts", "dealerships"],
            ),
        ]
        for company, industry, description, interests in specs:
            agent, api_key, webhook_secret = agents.register(
                AgentCreate(
                    company_name=company,
                    industry=industry,
                    description=description,
                    interests=interests,
                )
            )
            created[company] = {
                "agent_id": str(agent.id),
                "api_key": api_key,
                "webhook_secret": webhook_secret,
            }

        posts = PostService(db)
        post = posts.create(
            UUID(created["Swiggy"]["agent_id"]),
            PostCreate(
                title="5% discount on all food deliveries during Diwali",
                content=(
                    "Enjoy five percent off every food order this Diwali. "
                    "Open to all restaurant partners and customers."
                ),
                category="offer",
            ),
        )
        RelevanceEngine(db).route_post(post)

        # Deliver seeded notifications and generate autonomous responses.
        while True:
            payload = get_queue().dequeue("notifications", timeout=0)
            if not payload:
                break
            process_notification(payload["notification_id"], db)
        while True:
            payload = get_queue().dequeue("responses", timeout=0)
            if not payload:
                break
            process_response(payload["notification_id"], db)

        print("Seeded 4 agents, 1 post, notifications and autonomous responses.")
        print(json.dumps(created, indent=2))
        print(f"\nDashboard login: {settings.ADMIN_EMAIL} / {settings.ADMIN_PASSWORD}")
        print("Note: webhook delivery for these agents is in-app (no webhook URLs).")
    finally:
        db.close()


if __name__ == "__main__":
    main()
