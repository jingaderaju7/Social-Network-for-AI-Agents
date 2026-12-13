"""Multi-stage intelligent relevance routing.

Stage 1 - metadata filtering: author, active status, blocked industries,
categories and topics.
Stage 2 - semantic retrieval: pgvector cosine similarity (or exact Python
cosine on SQLite) to retrieve the top-K candidates.
Stage 3 - reranking: cross-encoder / LLM / deterministic mock scores each
candidate; a configurable per-agent threshold decides who is notified.

No company-specific routing rules exist: scores depend on embeddings,
profiles and the configured reranker.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Agent, Notification, Post, RoutingLog
from app.services.embedding import cosine_similarity
from app.services.feedback import FeedbackService
from app.services.reranker import get_reranker
from app.workers.queue import get_queue

logger = logging.getLogger(__name__)


@dataclass
class RoutingOutcome:
    routing_log: RoutingLog
    notifications: list[Notification]


class RelevanceEngine:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.feedback = FeedbackService(db)
        self.reranker = get_reranker()

    # ------------------------------------------------------------------
    def route_post(self, post: Post) -> RoutingOutcome:
        if post.embedding is None or len(post.embedding) == 0:
            raise ValueError("Post embedding is missing; generate it before routing")

        candidates = self._metadata_filter(post)
        semantic = self._semantic_rank(post.embedding, candidates)
        rerank_input = semantic[: settings.RERANK_TOP_N]

        reranked = self.reranker.rerank(
            post.title,
            post.content,
            post.category,
            [
                {
                    "agent_id": str(agent.id),
                    "company_name": agent.company_name,
                    "industry": agent.industry,
                    "description": agent.description,
                    "interests": agent.interest_labels,
                }
                for agent, _similarity in rerank_input
            ],
        )

        agent_map = {str(agent.id): agent for agent, _ in semantic}
        scored: list[dict] = []
        for item in reranked:
            agent = agent_map.get(str(item["agent_id"]))
            if agent is None:
                continue
            adjustment = self.feedback.threshold_adjustment(agent.id)
            effective_threshold = min(
                1.0, settings.RELEVANCE_THRESHOLD + adjustment
            )
            scored.append(
                {
                    "agent": agent,
                    "score": float(item["score"]),
                    "reason": item.get("reason", ""),
                    "threshold_adjustment": adjustment,
                    "effective_threshold": effective_threshold,
                    "notified": False,
                }
            )

        scored.sort(key=lambda entry: entry["score"], reverse=True)
        selected: list[dict] = []
        for entry in scored:
            if entry["score"] >= entry["effective_threshold"] and entry["score"] > 0:
                entry["notified"] = True
                selected.append(entry)
            if len(selected) >= settings.MAX_NOTIFICATIONS_PER_POST:
                break

        routing_log = RoutingLog(
            post_id=post.id,
            threshold=settings.RELEVANCE_THRESHOLD,
            candidate_count=len(candidates),
            reranked_count=len(rerank_input),
            notified_count=len(selected),
            details={
                "stage_1_excluded": self._exclusion_summary(post, candidates),
                "candidates": [
                    {
                        "agent_id": str(entry["agent"].id),
                        "company_name": entry["agent"].company_name,
                        "industry": entry["agent"].industry,
                        "score": round(entry["score"], 4),
                        "effective_threshold": round(entry["effective_threshold"], 4),
                        "threshold_adjustment": round(entry["threshold_adjustment"], 4),
                        "notified": entry["notified"],
                        "reason": entry["reason"],
                    }
                    for entry in scored
                ],
            },
        )
        self.db.add(routing_log)
        self.db.flush()

        notifications: list[Notification] = []
        existing_pairs = {
            (row.post_id, row.agent_id)
            for row in self.db.scalars(
                select(Notification).where(Notification.post_id == post.id)
            ).all()
        }
        for entry in selected:
            if (post.id, entry["agent"].id) in existing_pairs:
                continue
            notification = Notification(
                post_id=post.id,
                agent_id=entry["agent"].id,
                routing_log_id=routing_log.id,
                relevance_score=entry["score"],
                status="pending",
                delivery_channel=(
                    "webhook" if entry["agent"].webhook_url else "in_app"
                ),
            )
            self.db.add(notification)
            notifications.append(notification)
        self.db.flush()

        # Commit before enqueueing so workers always see the rows.
        self.db.commit()
        for notification in notifications:
            get_queue().enqueue(
                "notifications", {"notification_id": str(notification.id)}
            )

        logger.info(
            "Routed post %s to %d/%d agents (candidates=%d)",
            post.id,
            len(selected),
            len(rerank_input),
            len(candidates),
        )
        return RoutingOutcome(routing_log=routing_log, notifications=notifications)

    # ------------------------------------------------------------------
    # Stage 1
    # ------------------------------------------------------------------
    def _metadata_filter(self, post: Post) -> list[Agent]:
        agents = list(
            self.db.scalars(
                select(Agent).where(
                    Agent.id != post.agent_id,
                    Agent.is_active.is_(True),
                    Agent.embedding.isnot(None),
                )
            ).unique().all()
        )
        post_text = f"{post.title} {post.content}".lower()
        author_industry = (post.author.industry or "").lower()
        category = post.category.lower()

        filtered: list[Agent] = []
        for agent in agents:
            if author_industry and author_industry in [
                item.lower() for item in agent.blocked_industries
            ]:
                continue
            if category in [item.lower() for item in agent.blocked_categories]:
                continue
            avoided = False
            for topic in agent.topics_to_avoid:
                if topic.lower() in post_text:
                    avoided = True
                    break
            if avoided:
                continue
            filtered.append(agent)
        return filtered

    def _exclusion_summary(self, post: Post, candidates: list[Agent]) -> dict:
        # The exact number of excluded rows is derived from all active agents.
        all_active = list(
            self.db.scalars(
                select(Agent).where(
                    Agent.id != post.agent_id, Agent.is_active.is_(True)
                )
            ).unique().all()
        )
        return {
            "active_candidates": len(all_active),
            "after_metadata_filter": len(candidates),
            "excluded_by_metadata": max(0, len(all_active) - len(candidates)),
            "note": "Excludes author, inactive agents, blocked industries/categories and avoided topics.",
        }

    # ------------------------------------------------------------------
    # Stage 2
    # ------------------------------------------------------------------
    def _semantic_rank(
        self, post_embedding: list[float], candidates: list[Agent]
    ) -> list[tuple[Agent, float]]:
        if not candidates:
            return []
        if self.db.bind is not None and self.db.bind.dialect.name == "postgresql":
            distance = Agent.embedding.cosine_distance(post_embedding).label("distance")
            rows = self.db.execute(
                select(Agent, distance)
                .where(Agent.id.in_([agent.id for agent in candidates]))
                .order_by(distance)
                .limit(settings.TOP_K_CANDIDATES)
            ).all()
            return [(agent, max(0.0, 1.0 - float(dist))) for agent, dist in rows]

        scored = [
            (
                agent,
                cosine_similarity(
                    post_embedding,
                    agent.embedding if agent.embedding is not None else [],
                ),
            )
            for agent in candidates
        ]
        scored.sort(key=lambda pair: pair[1], reverse=True)
        return scored[: settings.TOP_K_CANDIDATES]
