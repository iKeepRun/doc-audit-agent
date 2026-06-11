"""Shared pytest fixtures for the doc-audit-agent test suite.

Goals:
  - In-memory SQLite per test (Base.metadata.create_all) so each test is
    hermetic and does not leak state.
  - Mock the Agnes LLM factory so no real network call is made.
  - Provide JWT auth headers aligned with `infra.auth.issue_access_token`.
  - Provide a `client` (httpx.AsyncClient) and a `seeded_db` (with 1
    document + 1 review + 3 risk_items of varying severity).
"""

from __future__ import annotations

import os
import uuid
from datetime import datetime
from typing import AsyncIterator

# --- Env setup BEFORE any app import so Settings picks them up. ---
# Tests must not touch the real DB. Use in-memory SQLite and a fixed
# JWT secret so issue_access_token works deterministically.
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("AGNES_API_KEY", "test-dummy-key")
os.environ.setdefault("AGNES_BASE_URL", "https://example.invalid/v1")
os.environ.setdefault("AGNES_MODEL", "agnes-2.0-flash")
os.environ.setdefault("JWT_SECRET", "test-jwt-secret-do-not-use-in-prod")
os.environ.setdefault("JWT_ALGORITHM", "HS256")
os.environ.setdefault("APP_ENV", "test")

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import BigInteger, Integer
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# IMPORTANT: imports must come after the env setup above.
from doc_audit_agent.config import settings  # noqa: E402
from doc_audit_agent.domain.models import Base  # noqa: E402


# ---------------------------------------------------------------------------
# SQLite BIGINT → INTEGER patch
# ---------------------------------------------------------------------------
# SQLite's INTEGER PRIMARY KEY is an alias for ROWID (auto-increment).
# BIGINT PRIMARY KEY in SQLite does NOT auto-increment, so inserts fail
# with "NOT NULL constraint failed: <table>.id". For tests we transparently
# substitute BigInteger with Integer so the schema actually works.
# Production uses Postgres (BigInteger) — see data_model_spec §1 D-1.
_BigInteger_orig = BigInteger


def _patched_big_integer(*args, **kwargs):
    inner = _BigInteger_orig(*args, **kwargs)
    return inner.with_variant(Integer(), "sqlite")


# Patch the symbol BEFORE the models module is evaluated for the second
# time (it is already imported above, but the patched type is now active
# for any subsequent `mapped_column(BigInteger, ...)` call and for
# `Base.metadata.create_all`).
import sqlalchemy as _sa
_sa.BigInteger = _patched_big_integer
import doc_audit_agent.domain.models as _models_mod
_models_mod.BigInteger = _patched_big_integer


# ---------------------------------------------------------------------------
# Database fixtures
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def db_engine(tmp_path):
    """Spin up a fresh SQLite engine backed by a temp file for the test.

    Why temp file instead of `:memory:` with cache=uuid?
    aiosqlite's `?cache=` query string isn't reliably parsed across versions,
    leading to "index already exists" errors when the same in-memory DB is
    reused. A unique temp file per test is bulletproof.

    We also `drop_all` first to make sure the file is fully clean (in case
    the tmp_path is reused between tests in some odd edge case).
    """
    db_file = tmp_path / f"test_{uuid.uuid4().hex}.db"
    url = f"sqlite+aiosqlite:///{db_file}"
    engine = create_async_engine(url, echo=False, future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    try:
        yield engine
    finally:
        await engine.dispose()
        try:
            db_file.unlink()
        except FileNotFoundError:
            pass


@pytest_asyncio.fixture
async def db(db_engine) -> AsyncIterator[AsyncSession]:
    """A single AsyncSession bound to the test engine.

    Each test gets a fresh session; we rollback at the end to keep the
    test hermetic (although in-memory is already isolated).
    """
    SessionLocal = async_sessionmaker(
        db_engine, class_=AsyncSession, expire_on_commit=False, autoflush=False
    )
    async with SessionLocal() as session:
        try:
            yield session
        finally:
            await session.rollback()


# ---------------------------------------------------------------------------
# FastAPI client fixture
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def client(db_engine) -> AsyncIterator[AsyncClient]:
    """httpx.AsyncClient wired to the FastAPI app.

    The `get_db` dependency is overridden with a per-request session bound
    to the same in-memory engine so the API sees the data seeded by
    individual tests.
    """
    from doc_audit_agent.deps import get_db
    from doc_audit_agent.main import app

    SessionLocal = async_sessionmaker(
        db_engine, class_=AsyncSession, expire_on_commit=False, autoflush=False
    )

    async def _override_get_db():
        async with SessionLocal() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = _override_get_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as c:
            yield c
    finally:
        app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Mock LLM
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_agnes(monkeypatch):
    """Replace `get_agnes_llm` with a FakeListChatModel so the workflow
    layer never hits the real Agnes endpoint.

    The factory itself is replaced on the module attribute, so calls in
    workflow/subagents resolve to the fake.
    """
    try:
        from langchain_core.language_models.fake_chat_models import (
            FakeListChatModel,
        )
    except Exception:  # pragma: no cover - environment fallback
        fake = None
        yield None
        return

    fake = FakeListChatModel(
        responses=[
            "Mocked agnes response 1",
            "Mocked agnes response 2",
            "Mocked agnes response 3",
            "Mocked agnes response 4",
        ]
    )

    # Patch at every common import path used by workflow/subagents.
    import doc_audit_agent.services.llm as llm_mod
    import doc_audit_agent.workflow.tools as tools_mod
    import doc_audit_agent.workflow.subagents as sub_mod

    monkeypatch.setattr(llm_mod, "get_agnes_llm", lambda *a, **kw: fake)
    monkeypatch.setattr(tools_mod, "get_agnes_llm", lambda *a, **kw: fake, raising=False)
    monkeypatch.setattr(sub_mod, "get_agnes_llm", lambda *a, **kw: fake, raising=False)
    try:
        monkeypatch.setattr(sub_mod.parse, "get_agnes_llm", lambda *a, **kw: fake, raising=False)
        monkeypatch.setattr(sub_mod.review, "get_agnes_llm", lambda *a, **kw: fake, raising=False)
        monkeypatch.setattr(sub_mod.redline, "get_agnes_llm", lambda *a, **kw: fake, raising=False)
        monkeypatch.setattr(sub_mod.cite, "get_agnes_llm", lambda *a, **kw: fake, raising=False)
    except Exception:
        pass

    yield fake


# ---------------------------------------------------------------------------
# Auth helpers
# ---------------------------------------------------------------------------

@pytest.fixture
def make_token():
    """Return a function that mints a JWT for a (reviewer, tenant, persona) triple."""
    from doc_audit_agent.infra.auth import issue_access_token

    def _make(
        reviewer_id: str = "1002",
        tenant_id: str = "t_test",
        persona: str = "p_b",
    ) -> str:
        token, _ = issue_access_token(
            reviewer_id=reviewer_id, tenant_id=tenant_id, persona=persona
        )
        return token

    return _make


@pytest.fixture
def auth_headers(make_token):
    """Default auth headers for the test tenant/reviewer."""
    token = make_token(reviewer_id="1002", tenant_id="t_test", persona="p_b")
    return {
        "Authorization": f"Bearer {token}",
        "X-Tenant-Id": "t_test",
    }


@pytest.fixture
def auth_headers_other_tenant(make_token):
    """Auth headers for a DIFFERENT tenant (used for tenant-isolation tests)."""
    token = make_token(reviewer_id="2002", tenant_id="t_other", persona="p_b")
    return {
        "Authorization": f"Bearer {token}",
        "X-Tenant-Id": "t_other",
    }


@pytest.fixture
def auth_headers_persona_a(make_token):
    """Auth headers for a p_a persona (full permissions, can sign)."""
    token = make_token(reviewer_id="1001", tenant_id="t_test", persona="p_a")
    return {
        "Authorization": f"Bearer {token}",
        "X-Tenant-Id": "t_test",
    }


# ---------------------------------------------------------------------------
# Seeded test data fixture
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def seeded_db(db):
    """Populate the in-memory DB with the bare minimum needed to exercise
    the HITL/signing flow.

    Layout (1 demo document + 1 review + 3 risk items of varying severity):
      - Reviewer 1001 (p_a, t_test)
      - Reviewer 1002 (p_b, t_test)
      - Playbook + published PlaybookVersion + 1 Rule
      - Document (status=parsed, sha256='b'*64)
      - Review (status=in_progress, current_reviewer_id=1002)
      - 3 RiskItems:
          ri1: severity=low,    status=open
          ri2: severity=medium, status=open
          ri3: severity=high,   status=open
    Returns the dict of seeded ids so individual tests can address them
    by name instead of by magic numbers.
    """
    from doc_audit_agent.domain.enums import (
        PlaybookStatus,
        ReviewStatus,
        RiskItemStatus,
        Severity,
    )
    from doc_audit_agent.domain.models import (
        Document,
        Playbook,
        PlaybookVersion,
        Review,
        Reviewer,
        RiskItem,
        RiskType,
        Rule,
    )

    # Reviewers
    r1 = Reviewer(
        id=1001,
        persona_role="p_a",
        display_name="法务总监",
        email="alice@t.test",
        role="general_counsel",
        status="active",
        tenant_id="t_test",
    )
    r2 = Reviewer(
        id=1002,
        persona_role="p_b",
        display_name="一线法务",
        email="bob@t.test",
        role="senior_counsel",
        status="active",
        tenant_id="t_test",
    )
    db.add_all([r1, r2])

    # Risk type
    rt = RiskType(
        code="COMPENSATION_CAP",
        name_cn="赔偿上限",
        name_en="Compensation Cap",
        category="赔偿类",
        is_system=True,
    )
    db.add(rt)
    await db.flush()

    # Playbook + version + rule
    pb = Playbook(
        name="Test Playbook",
        description="playbook used in tests",
        tenant_id="t_test",
        status=PlaybookStatus.PUBLISHED.value,
        hit_count=0,
        tags={},
    )
    db.add(pb)
    await db.flush()
    pv = PlaybookVersion(
        playbook_id=pb.id,
        version_no=1,
        change_note="init",
        published_at=datetime.utcnow(),
        locked=True,
        snapshot_json={"rules": []},
        tenant_id="t_test",
    )
    db.add(pv)
    await db.flush()
    pb.current_version_id = pv.id

    rule = Rule(
        playbook_version_id=pv.id,
        rule_code="R-TEST-001",
        title="测试规则",
        description="test rule",
        severity_default=Severity.HIGH.value,
        risk_type_id=rt.id,
        logic_id=90001,
        display_order=0,
        is_active=True,
        tenant_id="t_test",
    )
    db.add(rule)
    await db.flush()

    # Document
    doc = Document(
        status="parsed",
        sha256="b" * 64,
        original_filename="test.docx",
        mime_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        byte_size=2_000_000,
        page_count=10,
        uploaded_by=1002,
        playbook_version_id=pv.id,
        confidence_avg=0.95,
        object_key="uploads/test/test.docx",
        language="zh-CN",
        opt_in_train=False,
        tenant_id="t_test",
    )
    db.add(doc)
    await db.flush()

    # Review
    review = Review(
        document_id=doc.id,
        playbook_version_id=pv.id,
        status=ReviewStatus.IN_PROGRESS.value,
        current_reviewer_id=1002,
        thread_id="review-test-1",
        sla_expires_at=datetime.utcnow(),
        tenant_id="t_test",
    )
    db.add(review)
    await db.flush()

    # RiskItems: 1 low, 1 medium, 1 high (all open, no clause_id/rule_id FKs
    # wired for simplicity — but we DO set rule_id, otherwise tests on
    # citation_count may need adjustment).
    ri_low = RiskItem(
        review_id=review.id,
        clause_id=1,
        rule_id=rule.id,
        risk_type_id=rt.id,
        severity=Severity.LOW.value,
        status=RiskItemStatus.OPEN.value,
        summary="low risk demo",
        suggestion="none",
        agent_confidence=0.92,
        tenant_id="t_test",
    )
    ri_med = RiskItem(
        review_id=review.id,
        clause_id=2,
        rule_id=rule.id,
        risk_type_id=rt.id,
        severity=Severity.MEDIUM.value,
        status=RiskItemStatus.OPEN.value,
        summary="medium risk demo",
        suggestion="review",
        agent_confidence=0.85,
        tenant_id="t_test",
    )
    ri_high = RiskItem(
        review_id=review.id,
        clause_id=3,
        rule_id=rule.id,
        risk_type_id=rt.id,
        severity=Severity.HIGH.value,
        status=RiskItemStatus.OPEN.value,
        summary="high risk demo",
        suggestion="must reclassify or hitl",
        agent_confidence=0.78,
        tenant_id="t_test",
    )
    db.add_all([ri_low, ri_med, ri_high])
    await db.commit()

    return {
        "reviewer_pa_id": 1001,
        "reviewer_pb_id": 1002,
        "playbook_id": pb.id,
        "playbook_version_id": pv.id,
        "rule_id": rule.id,
        "document_id": doc.id,
        "review_id": review.id,
        "thread_id": review.thread_id,
        "risk_item_low_id": ri_low.id,
        "risk_item_medium_id": ri_med.id,
        "risk_item_high_id": ri_high.id,
        "document_sha256": doc.sha256,
    }
