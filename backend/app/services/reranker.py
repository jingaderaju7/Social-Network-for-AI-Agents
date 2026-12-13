"""Stage-3 reranking.

Supported implementations:
- ``mock``: deterministic lexical + industry affinity scoring (offline).
- ``llm``: batched LLM scoring through :class:`LLMService`.
- ``cross_encoder``: sentence-transformers CrossEncoder (optional dependency),
  falling back to the LLM reranker when the library is unavailable.
"""

from __future__ import annotations

import logging
from functools import lru_cache

from app.core.config import settings
from app.services.llm import get_llm_service

logger = logging.getLogger(__name__)


class Reranker:
    def __init__(self, kind: str, model: str) -> None:
        self.kind = kind
        self.model = model
        self._cross_encoder = None

    def rerank(
        self,
        post_title: str,
        post_content: str,
        post_category: str,
        candidates: list[dict],
    ) -> list[dict]:
        if not candidates:
            return []
        if self.kind == "cross_encoder":
            try:
                return self._cross_encoder_rerank(
                    post_title, post_content, post_category, candidates
                )
            except Exception as exc:  # pragma: no cover - optional dependency
                logger.warning("Cross-encoder unavailable, falling back to LLM: %s", exc)
        if self.kind in ("llm", "cross_encoder"):
            try:
                return get_llm_service().rerank(
                    post_title, post_content, post_category, candidates
                )
            except Exception as exc:
                logger.error("LLM reranking failed, falling back to mock: %s", exc)
        return self._mock_rerank(post_title, post_content, post_category, candidates)

    # ------------------------------------------------------------------
    def _mock_rerank(
        self,
        post_title: str,
        post_content: str,
        post_category: str,
        candidates: list[dict],
    ) -> list[dict]:
        from app.services.llm import _mock_reason, mock_relevance_score

        results = []
        for candidate in candidates:
            score = mock_relevance_score(
                post_title,
                post_content,
                post_category,
                candidate["company_name"],
                candidate["industry"],
                candidate["description"],
                candidate["interests"],
            )
            results.append(
                {
                    "agent_id": candidate["agent_id"],
                    "score": score,
                    "reason": _mock_reason(score, candidate["industry"], post_category),
                }
            )
        return results

    def _cross_encoder_rerank(
        self,
        post_title: str,
        post_content: str,
        post_category: str,
        candidates: list[dict],
    ) -> list[dict]:
        if self._cross_encoder is None:
            try:
                from sentence_transformers import CrossEncoder
            except ImportError as exc:  # pragma: no cover - optional dependency
                raise RuntimeError("sentence-transformers is not installed") from exc
            self._cross_encoder = CrossEncoder(self.model)

        post_text = f"{post_title}. {post_content} [{post_category}]"
        pairs = [
            [
                post_text,
                f"{candidate['company_name']} ({candidate['industry']}): "
                f"{candidate['description']} Interests: {', '.join(candidate['interests'])}",
            ]
            for candidate in candidates
        ]
        raw_scores = self._cross_encoder.predict(pairs)
        results = []
        for candidate, raw in zip(candidates, raw_scores, strict=False):
            # CrossEncoder raw scores are logits; squash to 0..1.
            score = 1.0 / (1.0 + pow(2.718281828, -float(raw)))
            results.append(
                {
                    "agent_id": candidate["agent_id"],
                    "score": max(0.0, min(1.0, score)),
                    "reason": "Cross-encoder relevance score.",
                }
            )
        return results


@lru_cache
def get_reranker() -> Reranker:
    return Reranker(kind=settings.RERANKER_TYPE, model=settings.RERANKER_MODEL)
