"""FastAPI dependency helpers.

Most dependencies (db session, auth) live in `infra/db.py` and
`infra/auth.py`; this module re-exports them for convenience and adds a
`tenant_filter` helper that services can compose.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import Column
from sqlalchemy.ext.asyncio import AsyncSession

from .infra.auth import get_current_reviewer, require_permission  # noqa: F401
from .infra.db import SessionLocal, get_db  # noqa: F401


def tenant_filter(model: type, tenant_id: str) -> list[Any]:
    """Return a list of SQLAlchemy filter expressions that constrain a query
    to a single tenant.

    Use as:
        stmt = select(MyModel).where(*tenant_filter(MyModel, ctx.tenant_id), *other_filters)
    """
    col: Column = getattr(model, "tenant_id")
    return [col == tenant_id]
