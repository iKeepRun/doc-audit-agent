"""API package: FastAPI routers."""

from fastapi import APIRouter

from . import (
    auth,
    batches,
    documents,
    exports,
    notifications,
    parse,
    playbooks,
    reviews,
    risk_items,
    rule_logics,
    security,
    sign,
    trace,
)

__all__ = [
    "auth",
    "documents",
    "security",
    "parse",
    "reviews",
    "trace",
    "notifications",
    "risk_items",
    "rule_logics",
    "sign",
    "exports",
    "playbooks",
    "batches",
    "all_routers",
]


def all_routers() -> list[APIRouter]:
    """Return every router in one list for main.py to mount."""
    return [
        auth.router,
        documents.router,
        security.router,
        parse.router,
        reviews.router,
        trace.router,
        notifications.router,
        risk_items.router,
        rule_logics.router,
        sign.router,
        exports.router,
        playbooks.router,
        batches.router,
    ]
