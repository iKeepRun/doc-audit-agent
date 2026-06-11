"""Integration test: UC-1 happy path (upload -> parse -> review -> sign).

Mirrors the S1 (upload) + S3 (parse) endpoints in `docs/08_API规范/api_spec-v1.0.md`.

This is the *upload* portion only. The full UC-1 walk (which requires
the workflow to spawn RiskItems, sign, etc.) lives in
`tests/e2e/test_mvp_flow.py`.
"""

from __future__ import annotations

import pytest

SHA = "c" * 64


@pytest.mark.asyncio
async def test_upload_happy_path(client, auth_headers):
    response = await client.post(
        "/api/v1/documents",
        headers=auth_headers,
        json={
            "original_filename": "happy.docx",
            "mime_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "byte_size": 1_234_567,
            "sha256": SHA,
            "object_key": "uploads/test/happy.docx",
            "playbook_version_id": "1",
            "language": "zh-CN",
            "opt_in_train": False,
        },
    )
    assert response.status_code in (200, 202)
    body = response.json()
    assert "data" in body
    assert body["data"]["document_id"]
    assert body["data"]["status"] == "pending"


@pytest.mark.asyncio
async def test_upload_unsupported_mime_returns_415(client, auth_headers):
    response = await client.post(
        "/api/v1/documents",
        headers=auth_headers,
        json={
            "original_filename": "evil.exe",
            "mime_type": "application/x-msdownload",
            "byte_size": 100,
            "sha256": SHA,
            "object_key": "uploads/test/evil.exe",
            "playbook_version_id": "1",
        },
    )
    assert response.status_code == 415
    body = response.json()
    assert body["error"]["code"] == "E_FORMAT_UNSUPPORTED"


@pytest.mark.asyncio
async def test_upload_oversize_returns_413(client, auth_headers, monkeypatch):
    """Force a small upload cap so we don't have to send 50MB."""
    from doc_audit_agent.config import settings

    monkeypatch.setattr(settings, "max_upload_bytes", 1_000, raising=False)
    response = await client.post(
        "/api/v1/documents",
        headers=auth_headers,
        json={
            "original_filename": "big.pdf",
            "mime_type": "application/pdf",
            "byte_size": 2_000,
            "sha256": SHA,
            "object_key": "uploads/test/big.pdf",
            "playbook_version_id": "1",
        },
    )
    assert response.status_code == 413
    body = response.json()
    assert body["error"]["code"] == "E_FILE_TOO_LARGE"


@pytest.mark.asyncio
async def test_upload_duplicate_sha256_returns_409(client, auth_headers):
    body = {
        "original_filename": "dup.docx",
        "mime_type": "application/pdf",
        "byte_size": 1_000,
        "sha256": SHA,
        "object_key": "uploads/test/dup.pdf",
        "playbook_version_id": "1",
    }
    r1 = await client.post("/api/v1/documents", headers=auth_headers, json=body)
    assert r1.status_code in (200, 202)
    r2 = await client.post("/api/v1/documents", headers=auth_headers, json=body)
    assert r2.status_code == 409
    assert r2.json()["error"]["code"] == "E_DUPLICATE_SHA256"


@pytest.mark.asyncio
async def test_upload_requires_auth(client):
    response = await client.post(
        "/api/v1/documents",
        json={
            "original_filename": "x",
            "mime_type": "application/pdf",
            "byte_size": 1,
            "sha256": "z" * 64,
            "object_key": "x",
        },
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_document_detail(client, auth_headers, seeded_db):
    doc_id = seeded_db["document_id"]
    response = await client.get(f"/api/v1/documents/{doc_id}", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["data"]["id"] == str(doc_id)
    assert body["data"]["status"] == "parsed"


@pytest.mark.asyncio
async def test_get_unknown_document_returns_404(client, auth_headers):
    response = await client.get("/api/v1/documents/999999", headers=auth_headers)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "E_NOT_FOUND_DOCUMENT"
