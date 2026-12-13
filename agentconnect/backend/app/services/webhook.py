"""Signed webhook delivery client.

Payload signature: HMAC-SHA256 over "<timestamp>.<raw body>" using the
agent's webhook secret. The timestamp allows receivers to reject replays.
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any

import httpx

from app.core.config import settings
from app.core.security import sign_webhook_payload

logger = logging.getLogger(__name__)


class WebhookDeliveryError(Exception):
    pass


class WebhookClient:
    def __init__(self, transport: httpx.BaseTransport | None = None) -> None:
        self._transport = transport

    def set_transport(self, transport: httpx.BaseTransport | None) -> None:
        self._transport = transport

    def build_payload(
        self,
        notification_id: str,
        post: dict[str, Any],
        relevance_score: float,
    ) -> dict[str, Any]:
        return {
            "id": notification_id,
            "event": "post.relevant",
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "data": {
                "notification_id": notification_id,
                "relevance_score": round(relevance_score, 4),
                "post": post,
            },
        }

    def deliver(
        self,
        url: str,
        secret: str,
        payload: dict[str, Any],
    ) -> tuple[bool, str]:
        body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
        timestamp = str(int(time.time()))
        signature = sign_webhook_payload(secret, timestamp, body)
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "AgentConnect-Webhook/1.0",
            "X-AgentConnect-Event": payload.get("event", "post.relevant"),
            "X-AgentConnect-Timestamp": timestamp,
            "X-AgentConnect-Signature": f"sha256={signature}",
        }
        try:
            with httpx.Client(
                timeout=settings.WEBHOOK_TIMEOUT_SECONDS, transport=self._transport
            ) as client:
                response = client.post(url, content=body.encode("utf-8"), headers=headers)
        except httpx.HTTPError as exc:
            return False, f"Network error: {exc.__class__.__name__}"
        if 200 <= response.status_code < 300:
            return True, f"HTTP {response.status_code}"
        return False, f"HTTP {response.status_code}: {response.text[:200]}"


webhook_client = WebhookClient()


def get_webhook_client() -> WebhookClient:
    return webhook_client
