"""Versioned API router."""

from fastapi import APIRouter

from app.api.v1 import agents, analytics, auth, comments, notifications, posts

api_router = APIRouter()
api_router.include_router(agents.router)
api_router.include_router(posts.router)
api_router.include_router(comments.router)
api_router.include_router(notifications.router)
api_router.include_router(analytics.router)
api_router.include_router(auth.router)
