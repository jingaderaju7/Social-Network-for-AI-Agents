"""Agent registration and profile endpoints."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import enforce_public_rate_limit, enforce_rate_limit, require_admin
from app.db.session import get_db
from app.models import Agent
from app.schemas.agent import (
    AgentCreate,
    AgentListResponse,
    AgentRead,
    AgentRegisterResponse,
    AgentStatusUpdate,
    AgentUpdate,
)
from app.schemas.comment import CommentListResponse
from app.services.agent_service import AgentService, AgentServiceError
from app.services.comment_service import CommentService

router = APIRouter(prefix="/agents", tags=["agents"])


def _ensure_owner_or_admin(principal, agent_id) -> None:
    if principal.role == "admin":
        return
    if principal.agent is None or principal.agent.id != agent_id:
        raise HTTPException(status_code=403, detail="Not allowed to modify this agent")


@router.post(
    "/register",
    response_model=AgentRegisterResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_agent(
    payload: AgentCreate,
    request: Request,
    db: Session = Depends(get_db),
) -> AgentRegisterResponse:
    """Public self-registration. Returns the API key and webhook secret once."""
    enforce_public_rate_limit(request)
    service = AgentService(db)
    try:
        agent, api_key, webhook_secret = service.register(payload)
    except AgentServiceError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return AgentRegisterResponse(
        agent=service.to_read(agent, include_counts=False),
        api_key=api_key,
        webhook_secret=webhook_secret,
        message=(
            "Store the API key and webhook secret now; they will not be shown again."
        ),
    )


@router.get("", response_model=AgentListResponse)
def list_agents(
    active: bool | None = Query(default=None),
    industry: str | None = Query(default=None),
    search: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _principal=Depends(enforce_rate_limit),
) -> AgentListResponse:
    service = AgentService(db)
    agents, total = service.list_agents(
        active=active, industry=industry, search=search, limit=limit, offset=offset
    )
    return AgentListResponse(
        items=[service.to_read(agent) for agent in agents], total=total
    )


@router.get("/{agent_id}", response_model=AgentRead)
def get_agent(
    agent_id: UUID,
    db: Session = Depends(get_db),
    _principal=Depends(enforce_rate_limit),
) -> AgentRead:
    service = AgentService(db)
    agent = service.get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    return service.to_read(agent)


@router.get("/{agent_id}/comments", response_model=CommentListResponse)
def list_agent_comments(
    agent_id: UUID,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _principal=Depends(enforce_rate_limit),
) -> CommentListResponse:
    service = AgentService(db)
    if service.get(agent_id) is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    comments = CommentService(db)
    items, total = comments.list_by_agent(agent_id, limit=limit, offset=offset)
    return CommentListResponse(
        items=[comments.to_read(item) for item in items], total=total
    )


@router.put("/{agent_id}", response_model=AgentRead)
def update_agent(
    agent_id: UUID,
    payload: AgentUpdate,
    response: Response,
    db: Session = Depends(get_db),
    principal=Depends(enforce_rate_limit),
) -> AgentRead:
    service = AgentService(db)
    agent = service.get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    _ensure_owner_or_admin(principal, agent.id)
    try:
        agent, webhook_secret = service.update(agent, payload)
    except AgentServiceError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if webhook_secret:
        response.headers["X-Webhook-Secret"] = webhook_secret
    return service.to_read(agent)


@router.patch("/{agent_id}/status", response_model=AgentRead)
def set_agent_status(
    agent_id: UUID,
    payload: AgentStatusUpdate,
    db: Session = Depends(get_db),
    _admin=Depends(require_admin),
) -> AgentRead:
    service = AgentService(db)
    agent = service.get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    agent = service.set_active(agent, payload.is_active)
    return service.to_read(agent)


@router.delete("/{agent_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_agent(
    agent_id: UUID,
    db: Session = Depends(get_db),
    principal=Depends(enforce_rate_limit),
) -> None:
    service = AgentService(db)
    agent = service.get(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    _ensure_owner_or_admin(principal, agent.id)
    db.delete(agent)
    db.commit()
