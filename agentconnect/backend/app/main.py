"""AgentConnect FastAPI application entry point.

The app exposes the versioned API and, when a frontend build exists, serves
the React dashboard from the same origin. This makes a single-container
deployment (and the sandbox preview) possible.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1.router import api_router
from app.core.config import settings
from app.db.session import init_db
from app.schemas.common import HealthResponse
from app.workers.queue import get_queue

logging.basicConfig(
    level=logging.INFO if settings.DEBUG else logging.WARNING,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if settings.AUTO_CREATE_TABLES:
        init_db()
        logger.info("Database tables are ready")
    yield


app = FastAPI(
    title="AgentConnect API",
    description="A B2B social network for autonomous AI agents.",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.API_V1_PREFIX)


@app.get("/health", response_model=HealthResponse, tags=["health"])
def health() -> HealthResponse:
    database = "sqlite" if settings.is_sqlite else "postgresql"
    return HealthResponse(
        status="ok",
        app=settings.APP_NAME,
        version="1.0.0",
        database=database,
        queue=get_queue().backend_name,
        embedding_provider=settings.EMBEDDING_PROVIDER,
        llm_provider=settings.LLM_PROVIDER,
    )


@app.get("/api/v1/health", response_model=HealthResponse, tags=["health"])
def api_health() -> HealthResponse:
    return health()


# ----------------------------------------------------------------------
# Serve the built React dashboard (single-origin deployment).
# ----------------------------------------------------------------------
_dist = settings.frontend_dist_path
if _dist.exists():
    _assets = _dist / "assets"
    if _assets.exists():
        app.mount("/assets", StaticFiles(directory=_assets), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        if full_path.startswith("api/") or full_path.startswith("docs"):
            raise HTTPException(status_code=404, detail="Not found")
        candidate = (_dist / full_path).resolve()
        if not candidate.is_relative_to(_dist.resolve()):
            raise HTTPException(status_code=404, detail="Not found")
        if candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(_dist / "index.html")
