# tools/dependencies.py
from fastapi import Request, HTTPException
from typing import Tuple, Optional

async def get_user_session(request: Request) -> Tuple[str, str, str, str]:
    """
    Returns (user_id, session_id, tenant_id, tenant_schema).
    Backward compatible: raise 401 if required bits missing.
    """
    # Prefer claims set by upstream auth (recommended)
    claims: Optional[dict] = getattr(request.state, "jwt_claims", None)

    user_id = None
    tenant_id = None

    if claims:
        user_id = int(claims.get("userId"))
        tenant_id = int(claims.get("tenantId"))

    # Fallbacks for dev/local
    # if not user_id:
    #     user_id = request.headers.get("X-User-ID")
    # if not tenant_id:
    #     tenant_id = request.headers.get("X-Tenant-ID")

    session_id = request.headers.get("X-Session-ID")

    if not user_id or not session_id or not tenant_id:
        raise HTTPException(status_code=401, detail="Missing auth/session/tenant context")

    tenant_schema = f"tenant_{tenant_id}"
    return user_id, session_id, tenant_id, tenant_schema