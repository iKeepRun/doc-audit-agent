"""Service layer: business logic.

Services are orchestration-free (no LangGraph). They:
- Operate on the `AsyncSession` provided by the API layer.
- Always include `tenant_id` in queries.
- Return ORM rows or Pydantic DTOs; never raw `dict`s.
- Raise domain errors (`domain.errors.DocAuditError`) which the global
  exception handler converts to the unified error envelope.
"""
