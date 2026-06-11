"""FastAPI application entry point.

Boot order:
  1. Build `app`
  2. Add CORS + request-id middleware
  3. Register exception handlers (domain errors → unified envelope)
  4. Initialize DB schema (MVP: `Base.metadata.create_all`)
  5. Mount all routers under `/api/v1`
  6. `GET /api/v1/health` for liveness

The LLM (`services.llm.get_agnes_llm`) is **not** instantiated here; the
`@lru_cache` factory is only triggered on the first real call.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import all_routers
from .api.auth import reviewer_router
from .api.shared import register_exception_handlers, request_id_middleware
from .config import settings
from .infra.db import SessionLocal, init_db

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize DB schema on startup; nothing else (no LLM call)."""
    logger.info("Starting Doc Audit Agent (env=%s)", settings.app_env)
    await init_db()
    # Best-effort seed (idempotent)
    try:
        from .infra.seed import seed
        async with SessionLocal() as session:
            await seed(session)
    except Exception:
        logger.exception("seed step failed; continuing without seed data")
    yield
    logger.info("Shutting down Doc Audit Agent")


def create_app() -> FastAPI:
    app = FastAPI(
        title="Doc Audit Agent API",
        version="0.1.0",
        description=(
            "Backend for AI-assisted legal contract review. "
            "50 endpoints across 12 microservices. See docs/08_API规范/api_spec-v1.0.md."
        ),
        lifespan=lifespan,
    )

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-Id"],
    )

    # Middlewares
    app.middleware("http")(request_id_middleware)

    # Exception handlers
    register_exception_handlers(app)

    # Mount routers under /api/v1
    prefix = settings.api_prefix
    for r in all_routers():
        app.include_router(r, prefix=prefix)

    # Reviewer router uses a different path prefix; mount separately
    app.include_router(reviewer_router, prefix=prefix)

    # Health check
    @app.get(f"{prefix}/health")
    async def health():
        return {
            "status": "ok",
            "env": settings.app_env,
            "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace(
                "+00:00", "Z"
            ),
            "version": "0.1.0",
        }

    return app


# Module-level app for `uvicorn doc_audit_agent.main:app`
app = create_app()
