# doc-review

## Description

Review product specifications, requirements, and core interaction flows for completeness, consistency, and acceptance criteria gaps.

## Trigger

Use when the user asks to review, audit, or validate product documents — specs, requirements, user stories, core interaction flows, or product briefs.

## Instructions

1. Read product documents:
   - `docs/01_业务调研/index.md` (and any nested documents)
   - `docs/03_业务问题建模/index.md`
   - `docs/04_核心交互链路设计/index.md`
   - `docs/05_产品原型规范/index.md`
2. Read any active spec from `specs/active/SPEC-*.md`
3. Read the master rules: `docs/00_setup/project_rules.md`
4. Check for:
   - Missing requirements (no priority, no acceptance criteria)
   - Scope creep (features outside the product brief)
   - Inconsistencies between requirements, flows, and prototypes
   - Missing edge cases or error handling
   - Vague acceptance criteria (not independently testable)
   - Missing user personas or journeys in `01_业务调研`
5. Cross-reference with `docs/07_数据模型/index.md` for domain gaps
6. Cross-reference with `docs/08_API规范/index.md` for integration gaps

## Output Format

```markdown
## Doc Review Findings

| ID | Area | Issue | Severity | Recommendation |
|---|---|---|---|---|
| DR-001 | requirements | ... | P0/P1/P2 | ... |

## Summary
- Total issues: N
- P0 (blocker): N
- P1 (should fix): N
- P2 (nice to have): N
```

Save findings to `artifacts/reports/doc-review-YYYYMMDD.md`.
