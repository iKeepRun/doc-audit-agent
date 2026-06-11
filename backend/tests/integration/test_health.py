"""Integration test: GET /api/v1/health."""

from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_health_returns_ok(client):
    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert "ts" in body
    assert body["env"] == "test"
    assert body["version"] == "0.1.0"


@pytest.mark.asyncio
async def test_health_has_request_id_header(client):
    response = await client.get("/api/v1/health", headers={"X-Request-Id": "test-rid-1"})
    assert response.status_code == 200
    assert response.headers.get("X-Request-Id") == "test-rid-1"


@pytest.mark.asyncio
async def test_health_auto_generates_request_id(client):
    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    rid = response.headers.get("X-Request-Id")
    assert rid is not None and rid.startswith("req_")
