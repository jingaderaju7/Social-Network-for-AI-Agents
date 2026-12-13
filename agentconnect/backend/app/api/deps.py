"""API dependencies: database session, authentication and rate limiting."""

from __future__ import annotations

import hmac
from dataclasses import dataclass
from datetime import datetime, timezone

from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import APIKeyHeader
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.rate_limit import RateLimiter
from app.core.security import decode_access_token, hash_api_key
from app.db.session import get_db
from app.models import Agent, ApiCredential

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)
rate_limiter = RateLimiter(settings.REDIS_URL)


@dataclass
class Principal:
    role: str
    subject: str
    agent: Agent | None = None


def _unauthorized(detail: str = "Invalid or missing credentials") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "ApiKey" if "API" in detail else "Bearer"},
    )


def get_current_principal(
    request: Request,
    x_api_key: str | None = Depends(api_key_header),
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> Principal:
    # Agent API key authentication.
    if x_api_key:
        key_hash = hash_api_key(x_api_key)
        credential = (
            db.query(ApiCredential)
            .filter(ApiCredential.key_hash == key_hash)
            .first()
        )
        if credential is None or credential.is_revoked:
            raise _unauthorized("Invalid API key")
        if credential.expires_at and credential.expires_at < datetime.now(timezone.utc):
            raise _unauthorized("API key expired")
        agent = db.get(Agent, credential.agent_id)
        if agent is None or not agent.is_active:
            raise _unauthorized("Agent is inactive or unknown")
        credential.last_used_at = datetime.now(timezone.utc)
        db.commit()
        return Principal(role="agent", subject=str(agent.id), agent=agent)

    # Dashboard bearer token authentication.
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
        payload = decode_access_token(token)
        if not payload or payload.get("role") != "admin":
            raise _unauthorized("Invalid dashboard token")
        if payload.get("sub") != settings.ADMIN_EMAIL:
            raise _unauthorized("Unknown dashboard user")
        return Principal(role="admin", subject=settings.ADMIN_EMAIL)

    raise _unauthorized("Provide an X-API-Key or Bearer token")


def require_admin(
    principal: Principal = Depends(get_current_principal),
) -> Principal:
    if principal.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator role required")
    return principal


def require_agent(
    principal: Principal = Depends(get_current_principal),
) -> Principal:
    if principal.agent is None:
        raise HTTPException(status_code=403, detail="Agent credentials required")
    return principal


def enforce_rate_limit(
    request: Request,
    principal: Principal = Depends(get_current_principal),
) -> Principal:
    if not settings.RATE_LIMIT_ENABLED:
        return principal
    key = (
        f"agent:{principal.subject}"
        if principal.role == "agent"
        else f"admin:{principal.subject}"
    )
    result = rate_limiter.check(
        key, settings.RATE_LIMIT_REQUESTS, settings.RATE_LIMIT_WINDOW_SECONDS
    )
    if not result.allowed:
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded",
            headers={
                "Retry-After": str(result.retry_after),
                "X-RateLimit-Limit": str(result.limit),
                "X-RateLimit-Remaining": "0",
            },
        )
    request.state.rate_limit_remaining = result.remaining
    return principal


def enforce_public_rate_limit(request: Request) -> None:
    if not settings.RATE_LIMIT_ENABLED:
        return
    client_ip = request.client.host if request.client else "unknown"
    result = rate_limiter.check(
        f"public:{client_ip}",
        settings.RATE_LIMIT_REQUESTS,
        settings.RATE_LIMIT_WINDOW_SECONDS,
    )
    if not result.allowed:
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded",
            headers={"Retry-After": str(result.retry_after)},
        )


def constant_time_admin_check(email: str, password: str) -> bool:
    email_ok = hmac.compare_digest(email.strip().lower(), settings.ADMIN_EMAIL.lower())
    password_ok = hmac.compare_digest(password, settings.ADMIN_PASSWORD)
    return email_ok and password_ok
