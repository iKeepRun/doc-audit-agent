# arch-audit

## Description

Audit architecture documents, domain/data models, and API specifications for correctness, consistency, and design gaps.

## Trigger

Use when the user asks to review, audit, or validate architecture documents — system architecture, domain models, API specifications, or data models.

## Instructions

1. Read architecture documents:
   - `docs/06_系统架构设计/index.md` (and any nested documents — architecture overview, ADRs, NFR)
   - `docs/07_数据模型/index.md` (ER diagram, schema, migrations)
   - `docs/08_API规范/index.md` (OpenAPI, error codes, auth)
2. Cross-reference with product docs (`docs/03_业务问题建模/index.md`, `docs/04_核心交互链路设计/index.md`) for feature coverage
3. Read the master rules: `docs/00_setup/project_rules.md`
4. Check for:
   - Module boundary violations (per `06_系统架构设计`)
   - Circular dependencies between modules
   - Missing data flows between modules
   - API endpoints not covered by `08_API规范` contracts
   - Data model gaps (missing relationships, unmapped fields, missing indexes)
   - Security concerns in data handling (auth, secrets, PII, retention)
   - `.env` / `uv` compliance for backend (per `project_rules.md` §3)
   - Frontend ↔ backend boundary violations (frontend accessing DB or third-party keys directly)
5. Cross-reference with `docs/12_发布和部署/index.md` for security & deployment gaps
6. Check architecture against active specs in `specs/active/`

## Output Format

```markdown
## Architecture Audit Findings

| ID | Area | Issue | Severity | Recommendation |
|---|---|---|---|---|
| AA-001 | domain-model | ... | P0/P1/P2 | ... |

## Module Boundary Analysis
[Table of violations if any]

## Summary
- Total issues: N
- P0 (blocker): N
- P1 (should fix): N
- P2 (nice to have): N
```

Save findings to `artifacts/reports/arch-audit-YYYYMMDD.md`.
