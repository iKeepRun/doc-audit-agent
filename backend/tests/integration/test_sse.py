"""Integration test: 4 个 SSE 端点 (api_spec §6).

Endpoints under test:
  - GET /api/v1/documents/{id}/parse-status          (S3-1)
  - GET /api/v1/reviews/{id}/trace/sse              (S5-2)
  - GET /api/v1/notifications/stream                (S6-4)
  - GET /api/v1/exports/{id}/status/stream          (S10 SSE)

We use httpx.AsyncClient with `stream=True` to consume the SSE feed
and verify:
  - Content-Type: text/event-stream
  - 至少 1 个业务事件 (e.g. step_update / agent_step / export_status)
  - 1 个 heartbeat (5s ping)
  - 401 当缺 auth (除 health)
"""

from __future__ import annotations

import json

import pytest


async def _read_sse_events(response, max_events: int = 5, timeout: float = 2.0):
    """Read up to `max_events` SSE events from a streaming response.

    The SSE response from sse_starlette has the shape:

        event: <event_name>
        data: <json string>
        \\n
        ...

    Returns: list of (event_name, data_dict).
    """
    events: list[tuple[str, dict]] = []
    current_event: str | None = None
    current_data: list[str] = []
    # The response is an httpx.Response in stream mode; iterate over text
    # lines. sse_starlette uses \\n\\n as the record delimiter.
    async for line in response.aiter_lines():
        if line == "":
            if current_event is not None and current_data:
                try:
                    parsed = json.loads("\n".join(current_data))
                except Exception:
                    parsed = {"_raw": "\n".join(current_data)}
                events.append((current_event, parsed))
                current_event = None
                current_data = []
            if len(events) >= max_events:
                break
            continue
        if line.startswith("event:"):
            current_event = line[len("event:"):].strip()
        elif line.startswith("data:"):
            current_data.append(line[len("data:"):].strip())
    return events


# ---------------------------------------------------------------------------
# S3-1: parse-status SSE
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_sse_parse_status(client, seeded_db, auth_headers):
    doc_id = seeded_db["document_id"]
    async with client.stream(
        "GET", f"/api/v1/documents/{doc_id}/parse-status", headers=auth_headers
    ) as response:
        # Content-Type for SSE
        ct = response.headers.get("content-type", "")
        assert "text/event-stream" in ct.lower() or "sse" in ct.lower()
        events = await _read_sse_events(response, max_events=10)
    names = [e[0] for e in events]
    # 必有 step_update / document_status / heartbeat 之一
    assert any(n in names for n in ("step_update", "document_status")), names
    # 应有 heartbeat
    assert "heartbeat" in names, f"missing heartbeat in {names}"


# ---------------------------------------------------------------------------
# S5-2: trace SSE
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_sse_review_trace(client, seeded_db, auth_headers):
    review_id = seeded_db["review_id"]
    async with client.stream(
        "GET", f"/api/v1/reviews/{review_id}/trace/sse", headers=auth_headers
    ) as response:
        ct = response.headers.get("content-type", "")
        assert "text/event-stream" in ct.lower() or "sse" in ct.lower()
        events = await _read_sse_events(response, max_events=10)
    names = [e[0] for e in events]
    # MVP 没有 agent_step 时也至少要有 heartbeat
    assert "heartbeat" in names, f"missing heartbeat in {names}"


# ---------------------------------------------------------------------------
# S6-4: notifications stream
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_sse_notifications(client, auth_headers):
    async with client.stream(
        "GET", "/api/v1/notifications/stream", headers=auth_headers
    ) as response:
        ct = response.headers.get("content-type", "")
        assert "text/event-stream" in ct.lower() or "sse" in ct.lower()
        events = await _read_sse_events(response, max_events=5)
    names = [e[0] for e in events]
    # 至少要有 heartbeat
    assert "heartbeat" in names, f"missing heartbeat in {names}"


# ---------------------------------------------------------------------------
# S10 SSE: export status
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_sse_export_status(client, seeded_db, auth_headers, db):
    """Create an export task, then stream its status."""
    from doc_audit_agent.domain.enums import ExportStatus
    from doc_audit_agent.domain.models import ExportTask

    doc_id = seeded_db["document_id"]
    task = ExportTask(
        document_id=doc_id,
        format="pdf",
        status=ExportStatus.QUEUED.value,
        requested_by=1002,
        tenant_id="t_test",
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)
    export_id = task.id

    async with client.stream(
        "GET", f"/api/v1/exports/{export_id}/status/stream", headers=auth_headers
    ) as response:
        ct = response.headers.get("content-type", "")
        assert "text/event-stream" in ct.lower() or "sse" in ct.lower()
        events = await _read_sse_events(response, max_events=5)
    names = [e[0] for e in events]
    assert "export_status" in names, f"missing export_status in {names}"
    assert "heartbeat" in names, f"missing heartbeat in {names}"


# ---------------------------------------------------------------------------
# SSE auth: 401 when missing
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_sse_parse_status_requires_auth(client, seeded_db):
    doc_id = seeded_db["document_id"]
    response = await client.get(f"/api/v1/documents/{doc_id}/parse-status")
    assert response.status_code == 401
