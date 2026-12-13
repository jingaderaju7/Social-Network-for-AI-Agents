"""Dashboard authentication endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import (
    constant_time_admin_check,
    enforce_public_rate_limit,
    require_admin,
)
from app.core.security import create_access_token
from app.db.session import get_db
from app.schemas.auth import AdminUser, LoginRequest, TokenResponse

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    _db: Session = Depends(get_db),
) -> TokenResponse:
    enforce_public_rate_limit(request)
    if not constant_time_admin_check(payload.email, payload.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    token = create_access_token(subject=settings_admin_email(), role="admin")
    return TokenResponse(
        access_token=token,
        admin=AdminUser(email=settings_admin_email(), role="admin"),
    )


@router.get("/me", response_model=AdminUser)
def me(_admin=Depends(require_admin)) -> AdminUser:
    return AdminUser(email=_admin.subject, role=_admin.role)


def settings_admin_email() -> str:
    from app.core.config import settings

    return settings.ADMIN_EMAIL
