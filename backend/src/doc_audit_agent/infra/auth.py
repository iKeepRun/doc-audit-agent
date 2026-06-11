"""JWT decoding + multi-tenant guard.

Per `docs/08_API规范/api_spec-v1.0.md` §1.1, §1.2 and
`docs/06_系统架构设计/frontend_backend_boundary_spec-v1.0.md` §1 P-1:
- Every non-public endpoint requires `Authorization: Bearer <jwt>`
- The JWT must carry `sub` (reviewer_id), `tenant_id`, `persona`, `exp`
- `X-Tenant-Id` header MUST match `jwt.tenant_id`; mismatch → E_PERM_TENANT_MISMATCH (401)
- All SQL queries must include `WHERE tenant_id = :tenant` (enforced via TenantContext)
"""

from __future__ import annotations

import time
from typing import Optional

import jwt
from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ..config import settings
from ..domain.errors import EPermTenantMismatch
from ..domain.schemas import TenantContext

bearer_scheme = HTTPBearer(auto_error=False)


# ---------------------------------------------------------------------------
# Token helpers
# ---------------------------------------------------------------------------

def issue_access_token(
    reviewer_id: str,
    tenant_id: str,
    persona: str,
    expires_in: Optional[int] = None,
) -> tuple[str, int]:
    """Issue a signed JWT. Returns (token, expires_in_seconds)."""
    exp_seconds = (expires_in or settings.jwt_expires_min) * 60
    payload = {
        "sub": str(reviewer_id),
        "tenant_id": tenant_id,
        "persona": persona,
        "iat": int(time.time()),
        "exp": int(time.time()) + exp_seconds,
    }
    token = jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    return token, exp_seconds


def decode_token(token: str) -> dict:
    """Decode and validate a JWT. Raises `jwt.PyJWTError` on failure."""
    return jwt.decode(
        token,
        settings.jwt_secret,
        algorithms=[settings.jwt_algorithm],
    )


# ---------------------------------------------------------------------------
# FastAPI dependency
# ---------------------------------------------------------------------------

async def get_current_reviewer(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    x_tenant_id: Optional[str] = Header(default=None, alias="X-Tenant-Id"),
) -> TenantContext:
    """Resolve the current reviewer from the request.

    Flow:
      1. Pull JWT from `Authorization: Bearer ...`
      2. Decode it (raises 401 on failure)
      3. Pull `X-Tenant-Id` header
      4. Verify they match → 401 E_PERM_TENANT_MISMATCH if not
      5. Stash a `request_id` for the response envelope
    """
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "E_PERM_TENANT_MISMATCH"},
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_token(credentials.credentials)
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail={"code": "E_PERM_TENANT_MISMATCH"})
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail={"code": "E_PERM_TENANT_MISMATCH"})

    jwt_tenant = payload.get("tenant_id")
    reviewer_id = payload.get("sub")
    persona = payload.get("persona", "p_c")

    if not reviewer_id or not jwt_tenant:
        raise HTTPException(status_code=401, detail={"code": "E_PERM_TENANT_MISMATCH"})

    if x_tenant_id is None or x_tenant_id != jwt_tenant:
        # 401 with domain-style code; envelope is added by the global handler.
        err = EPermTenantMismatch(jwt_tenant=jwt_tenant, header_tenant=x_tenant_id)
        raise HTTPException(
            status_code=err.http_status,
            detail={"code": err.code, "message": err.message, "details": err.details},
        )

    return TenantContext(
        reviewer_id=str(reviewer_id),
        tenant_id=str(jwt_tenant),
        persona=str(persona),
        raw_token=credentials.credentials,
    )


# ---------------------------------------------------------------------------
# Persona-based permission gate
# ---------------------------------------------------------------------------

PERSONA_PERMISSIONS: dict[str, set[str]] = {
    "p_a": {
        "playbook.write",
        "playbook.read",
        "review.read",
        "review.sign",
        "review.export",
        "document.upload",
        "document.read",
        "risk.read",
        "risk.action",
        "risk.comment",
        "reviewer.read",
    },
    "p_b": {
        "playbook.read",
        "review.read",
        "document.upload",
        "document.read",
        "risk.read",
        "risk.action",
        "risk.comment",
    },
    "p_c": {
        "playbook.read",
        "review.read",
        "document.upload",
        "document.read",
        "risk.read",
        "risk.comment",
    },
    "p_d": {
        "playbook.read",
        "review.read",
        "review.export",
        "document.read",
        "risk.read",
    },
}


def require_permission(permission: str):
    """Factory: returns a FastAPI dependency that enforces a persona permission."""

    async def _dep(ctx: TenantContext = Depends(get_current_reviewer)) -> TenantContext:
        allowed = PERSONA_PERMISSIONS.get(ctx.persona, set())
        if permission not in allowed:
            from ..domain.errors import EPermRoleInsufficient  # local import to avoid cycle

            err = EPermRoleInsufficient(
                required=[permission], actual=ctx.persona
            )
            raise HTTPException(
                status_code=err.http_status,
                detail={"code": err.code, "message": err.message},
            )
        return ctx

    return _dep
