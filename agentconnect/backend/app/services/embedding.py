"""Embedding generation.

Providers:
- ``mock``: deterministic hashed bag-of-words embeddings. No network access,
  useful for local development and automated tests. It is *not* a production
  semantic model and is clearly labelled as such.
- ``openai``: any OpenAI-compatible /embeddings endpoint.
- ``sentence_transformers``: local sentence-transformers model (optional extra).
"""

from __future__ import annotations

import hashlib
import math
import re
from functools import lru_cache

import httpx

from app.core.config import settings

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "in",
    "is", "it", "its", "of", "on", "or", "that", "the", "this", "to", "was",
    "were", "will", "with", "we", "our", "your", "you", "their", "they", "all",
    "any", "can", "may", "new", "get", "up", "out", "over", "under", "into",
}

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _stem(word: str) -> str:
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith("sses"):
        return word[:-2]
    if word.endswith("ing") and len(word) > 5:
        return word[:-3]
    if word.endswith("ed") and len(word) > 4:
        return word[:-2]
    if word.endswith("es") and len(word) > 4 and not word.endswith("ss"):
        return word[:-2]
    if word.endswith("s") and len(word) > 3 and not word.endswith("ss"):
        return word[:-1]
    return word


def tokenize(text: str) -> list[str]:
    words = _TOKEN_RE.findall(text.lower())
    return [_stem(word) for word in words if word not in STOPWORDS and len(word) > 1]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) == 0 or len(b) == 0 or len(a) != len(b):
        return 0.0
    dot = 0.0
    norm_a = 0.0
    norm_b = 0.0
    for x, y in zip(a, b):
        dot += x * y
        norm_a += x * x
        norm_b += y * y
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (math.sqrt(norm_a) * math.sqrt(norm_b))


def _hash_token(token: str, dimension: int) -> list[int]:
    digest = hashlib.sha256(token.encode("utf-8")).digest()
    return [
        int.from_bytes(digest[0:4], "big") % dimension,
        int.from_bytes(digest[4:8], "big") % dimension,
        int.from_bytes(digest[8:12], "big") % dimension,
    ]


def mock_embed(text: str, dimension: int) -> list[float]:
    """Deterministic hashed embedding. Similar texts share token hashes."""
    vector = [0.0] * dimension
    tokens = tokenize(text)
    if not tokens:
        tokens = ["empty"]
    counts: dict[str, int] = {}
    for token in tokens:
        counts[token] = counts.get(token, 0) + 1
    for token, count in counts.items():
        weight = 1.0 + math.log(count)
        for index in _hash_token(token, dimension):
            vector[index] += weight
    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0:
        vector[0] = 1.0
        return vector
    return [value / norm for value in vector]


class EmbeddingService:
    def __init__(self, provider: str, dimension: int, model: str) -> None:
        self.provider = provider
        self.dimension = dimension
        self.model = model
        self._client: httpx.Client | None = None
        self._st_model = None

    # ------------------------------------------------------------------
    def embed(self, text: str) -> list[float]:
        text = (text or "").strip()
        if self.provider == "mock":
            return mock_embed(text, self.dimension)
        if self.provider == "openai":
            return self._openai_embed(text)
        if self.provider == "sentence_transformers":
            return self._sentence_transformers_embed(text)
        raise ValueError(f"Unsupported embedding provider: {self.provider}")

    def embed_many(self, texts: list[str]) -> list[list[float]]:
        return [self.embed(text) for text in texts]

    # ------------------------------------------------------------------
    def _openai_embed(self, text: str) -> list[float]:
        if not settings.OPENAI_API_KEY:
            raise RuntimeError("OPENAI_API_KEY is not configured")
        if self._client is None:
            self._client = httpx.Client(timeout=30.0)
        response = self._client.post(
            f"{settings.OPENAI_BASE_URL.rstrip('/')}/embeddings",
            headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
            json={"model": self.model, "input": text[:8000]},
        )
        response.raise_for_status()
        payload = response.json()
        try:
            vector = payload["data"][0]["embedding"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ValueError("Malformed embedding response") from exc
        if len(vector) != self.dimension:
            raise ValueError(
                f"Embedding dimension mismatch: expected {self.dimension}, got {len(vector)}"
            )
        return [float(value) for value in vector]

    def _sentence_transformers_embed(self, text: str) -> list[float]:
        if self._st_model is None:
            try:
                from sentence_transformers import SentenceTransformer
            except ImportError as exc:  # pragma: no cover - optional dependency
                raise RuntimeError(
                    "sentence-transformers is not installed. Install it with "
                    "`pip install sentence-transformers` or use another provider."
                ) from exc
            self._st_model = SentenceTransformer(self.model)
        vector = self._st_model.encode(text, normalize_embeddings=True)
        result = [float(value) for value in vector]
        if len(result) != self.dimension:
            raise ValueError(
                f"Model '{self.model}' produced {len(result)} dimensions but "
                f"EMBEDDING_DIMENSION={self.dimension}"
            )
        return result


@lru_cache
def get_embedding_service() -> EmbeddingService:
    return EmbeddingService(
        provider=settings.EMBEDDING_PROVIDER,
        dimension=settings.EMBEDDING_DIMENSION,
        model=settings.EMBEDDING_MODEL,
    )
