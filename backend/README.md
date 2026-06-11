# Doc Audit Agent — Backend

FastAPI backend for the Doc Audit Agent. Implements the 12 microservice APIs and the 22-table data model described in `docs/08_API规范/api_spec-v1.0.md` and `docs/06_系统架构设计/data_model_spec-v1.0.md`.

> **Scope of this package (Teammate 3)**: API + Domain + Service + Infra layers.
> **Out of scope**: LangGraph workflow orchestration (`workflow/`) and tests (`tests/`) — owned by other teammates.

---

## Quick start (dev)

```bash
# 1. Install dependencies
uv sync

# 2. Create local .env from template (NEVER commit the real one)
cp .env.example .env
# Then edit .env to put the real AGNES_API_KEY + JWT_SECRET

# 3. Run dev server (loads .env automatically)
uv run uvicorn doc_audit_agent.main:app --reload --host 0.0.0.0 --port 8000

# Or use the helper script
./scripts/run_dev.sh
```

API base URL: `http://localhost:8000/api/v1`
OpenAPI docs: `http://localhost:8000/docs`

---

## Configuration (env vars)

All configuration is loaded from environment variables / `.env` via `pydantic-settings`. **No secrets are hard-coded.**

See `.env.example` for the full list. Key variables:

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | Async SQLAlchemy URL. Default: `sqlite+aiosqlite:///./doc_audit.db` |
| `AGNES_API_KEY` | API key for the LLM endpoint (Agnes 2.0 Flash, OpenAI-compatible) |
| `AGNES_BASE_URL` | LLM base URL. Default: `https://apihub.agnes-ai.com/v1` |
| `AGNES_MODEL` | Model name. Default: `agnes-2.0-flash` |
| `JWT_SECRET` | HS256 secret for signing JWTs. **Rotate per environment.** |
| `JWT_EXPIRES_MIN` | Access token lifetime in minutes. Default: `60` |
| `MAX_UPLOAD_BYTES` | Upload size limit (defense in depth). Default: `52428800` (50 MB) |

---

## Project layout

```
backend/
├── pyproject.toml
├── .env.example
├── scripts/
│   ├── run_dev.sh
│   └── seed_data.py
└── src/doc_audit_agent/
    ├── main.py              # FastAPI app + CORS + router registration
    ├── config.py            # pydantic-settings: reads .env
    ├── deps.py              # FastAPI dependencies (db session, current reviewer)
    │
    ├── api/                 # HTTP layer (50 endpoints across 12 services)
    │   ├── auth.py          # AUTH-1..4
    │   ├── documents.py     # S1
    │   ├── security.py      # S2
    │   ├── parse.py         # S3
    │   ├── reviews.py       # S4
    │   ├── trace.py         # S5
    │   ├── notifications.py # S6
    │   ├── risk_items.py    # S7
    │   ├── rule_logics.py   # S8
    │   ├── sign.py          # S9
    │   ├── exports.py       # S10
    │   ├── playbooks.py     # S11
    │   ├── batches.py       # S12
    │   └── shared.py        # Response envelopes, pagination, SSE helpers
    │
    ├── domain/              # Pure domain layer
    │   ├── enums.py         # 8 shared enums (DocumentStatus / Severity / …)
    │   ├── errors.py        # 30 business error codes + helpers
    │   ├── state_machine.py # 4 state machines + illegal-transition guard
    │   ├── models.py        # SQLAlchemy ORM (22 entities from data_model_spec)
    │   └── schemas.py       # Pydantic request/response DTOs
    │
    ├── services/            # Business logic (orchestration-free)
    │   ├── llm.py           # ChatOpenAI factory (lru_cache, no startup call)
    │   ├── upload.py        # sha256 / size / mime validation
    │   ├── parse_service.py # parse status & clause listing
    │   ├── review_service.py# review lifecycle
    │   ├── issue_service.py # risk item 5 actions + state transitions
    │   ├── sign_service.py  # signing + hash check
    │   ├── notification_service.py
    │   └── export_service.py
    │
    └── infra/               # Cross-cutting infrastructure
        ├── db.py            # Async SQLAlchemy engine + session factory
        ├── auth.py          # JWT decode + X-Tenant-Id check
        └── seed.py          # Seed test reviewers / risk types / playbooks
```

---

## Design rules enforced in this package

These come from `docs/00_setup/project_rules.md` + `docs/06_系统架构设计/frontend_backend_boundary_spec-v1.0.md` and are **enforced in code**:

| Rule | Where |
|---|---|
| 4 state machines + illegal-transition guard | `domain/state_machine.py` |
| 30 business error codes | `domain/errors.py` |
| All SQL filtered by `tenant_id` | `infra/auth.py` (`get_current_reviewer`); repository-style helpers in services |
| All IDs serialized as strings in JSON | `domain/schemas.py` (`str_id` helpers) |
| Cross-tenant access → `E_PERM_TENANT_MISMATCH` (401) | `infra/auth.py` |
| R-1~R-10 server-side validation | `services/issue_service.py`, `services/sign_service.py` |
| R-8 Playbook locked after publish | `services/playbooks.py` |
| LLM not called at startup | `services/llm.py` (`@lru_cache`, lazy) |
| No hard-coded API key | `config.py` reads from env |

---

## Endpoints (50 + 4 SSE)

| Service | Path prefix | Count |
|---|---|---|
| S1 Upload | `/api/v1/documents` | 4 |
| S2 Security | `/api/v1/security` | 2 |
| S3 Parse | `/api/v1/documents/{id}/parse-*` | 4 (1 SSE) |
| S4 Review | `/api/v1/reviews` | 4 |
| S5 Trace | `/api/v1/reviews/{id}/trace` + `/api/v1/agent-steps` | 4 (1 SSE) |
| S6 Notification | `/api/v1/notifications` | 4 (1 SSE) |
| S7 Issue | `/api/v1/risk-items` | 6 |
| S8 Rule Logic | `/api/v1/rule-logics` | 2 |
| S9 Sign | `/api/v1/reviews/{id}/sign` | 2 |
| S10 Export | `/api/v1/exports` | 3 |
| S11 Playbook | `/api/v1/playbooks`, `/api/v1/playbook-versions`, `/api/v1/risk-types` | 8 |
| S12 Batch | `/api/v1/batches` | 4 |
| Auth + Reviewer | `/api/v1/auth`, `/api/v1/reviewers` | 4 |
| **Total** | | **~50 + 3 SSE** |

The 4th SSE (`/api/v1/exports/{id}/status/stream`) is mounted under the exports router.

---

## Database

MVP uses **SQLite** via `aiosqlite` for zero-config dev. The same SQLAlchemy 2.x async code path works against Postgres/MySQL by switching `DATABASE_URL`. DDL is auto-created on first run (`Base.metadata.create_all`) so seeding works out of the box.

For production: switch `DATABASE_URL` to Postgres + run Alembic migrations (not in this MVP package — owned by infra team).

---

## What this package does NOT do

- No LangGraph / LangChain workflow orchestration (Teammate 1 + 2)
- No unit / integration tests (Teammate 4)
- No real LLM calls during startup (lazy via `lru_cache`)
- No modification of any file in `docs/`
