"""Shared API utilities.

- Unified response envelope `{ data, request_id, ts }` (api_spec §1.5)
- Unified error envelope `{ error: { code, message, ... } }`
- Global exception handler that converts domain errors to that envelope
- Pagination params parser
- SSE helpers built on `sse-starlette`
- A small `request_id` middleware so every response carries a correlation id
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, AsyncIterator

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from sse_starlette.sse import EventSourceResponse

from ..domain.errors import (
    DocAuditError,
    EValidationRequired,
)
from ..domain.schemas import Pagination

logger = logging.getLogger(__name__)

REQUEST_ID_HEADER = "X-Request-Id"


# ---------------------------------------------------------------------------
# Request ID middleware
# ---------------------------------------------------------------------------

async def request_id_middleware(request: Request, call_next):
    rid = request.headers.get(REQUEST_ID_HEADER) or f"req_{uuid.uuid4().hex[:12]}"
    request.state.request_id = rid
    response: Response = await call_next(request)
    response.headers[REQUEST_ID_HEADER] = rid
    return response


# ---------------------------------------------------------------------------
# Envelope builders
# ---------------------------------------------------------------------------

def _ts() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace(
        "+00:00", "Z"
    )


def ok_envelope(data: Any, request_id: str) -> dict[str, Any]:
    return {"data": data, "request_id": request_id, "ts": _ts()}


def paginated_envelope(
    items: list[Any],
    page: int,
    page_size: int,
    total: int,
    request_id: str,
) -> dict[str, Any]:
    total_pages = (total + page_size - 1) // page_size if total else 0
    return {
        "data": items,
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": total_pages,
            "has_next": page < total_pages,
        },
        "request_id": request_id,
        "ts": _ts(),
    }


# ---------------------------------------------------------------------------
# Exception handlers
# ---------------------------------------------------------------------------

def _request_id_for(request: Request) -> str:
    return getattr(request.state, "request_id", f"req_{uuid.uuid4().hex[:12]}")


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(DocAuditError)
    async def _domain_error_handler(request: Request, exc: DocAuditError):
        rid = _request_id_for(request)
        return JSONResponse(
            status_code=exc.http_status,
            content=exc.to_envelope(rid, _ts()),
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error_handler(request: Request, exc: RequestValidationError):
        rid = _request_id_for(request)
        # Translate Pydantic errors into a domain-style E_VALIDATION_REQUIRED
        fields = sorted({loc for err in exc.errors() for loc in [str(err.get("loc", ""))]})
        err = EValidationRequired(fields=[f for f in fields if f])
        return JSONResponse(
            status_code=err.http_status,
            content=err.to_envelope(rid, _ts()),
        )

    @app.exception_handler(Exception)
    async def _unhandled_error_handler(request: Request, exc: Exception):
        rid = _request_id_for(request)
        logger.exception("unhandled error rid=%s", rid)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": {
                    "code": "E_INTERNAL_UNKNOWN",
                    "http_status": 500,
                    "message": "Internal server error",
                    "internal_code": "unhandled_exception",
                    "request_id": rid,
                    "timestamp": _ts(),
                    "details": {"type": exc.__class__.__name__},
                }
            },
        )


# ---------------------------------------------------------------------------
# Pagination helpers
# ---------------------------------------------------------------------------

def parse_pagination(page: int = 1, page_size: int = 20) -> tuple[int, int]:
    page = max(1, page)
    page_size = max(1, min(100, page_size))
    return page, page_size


def build_pagination(page: int, page_size: int, total: int) -> Pagination:
    total_pages = (total + page_size - 1) // page_size if total else 0
    return Pagination(
        page=page,
        page_size=page_size,
        total=total,
        total_pages=total_pages,
        has_next=page < total_pages,
    )


# ---------------------------------------------------------------------------
# SSE helpers
# ---------------------------------------------------------------------------

def sse_response(
    events: AsyncIterator[dict[str, Any]],
    ping_interval: int = 5,
) -> EventSourceResponse:
    """Wrap a stream of `{event, data}` dicts in an SSE response."""
    async def _generator():
        async for ev in events:
            yield {
                "event": ev.get("event", "message"),
                "data": ev.get("data", ""),
            }
    return EventSourceResponse(_generator(), ping=ping_interval)
