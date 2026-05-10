"""
FastAPI dependencies (admin-only routes).
"""
from fastapi import HTTPException, Request

from . import auth as authz
from . import config as app_config


def require_admin(request: Request) -> bool:
    """
    When ``IAS_REQUIRE_AUTH`` is off, export/admin routes stay open (LAN pilot).
    When on, ``Authorization: Bearer`` must resolve to role **admin**.
    """
    if not app_config.IAS_REQUIRE_AUTH:
        return True
    token = authz.extract_bearer(request)
    role = None
    if token:
        role = authz.resolve_role_from_token(
            token,
            api_token=app_config.IAS_API_TOKEN,
            api_token_role=app_config.IAS_API_TOKEN_ROLE_PARSED,
            admin_token=app_config.IAS_ADMIN_TOKEN,
            jwt_secret=app_config.IAS_JWT_SECRET,
            jwt_audience=app_config.IAS_JWT_AUDIENCE,
        )
    if role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Admin role required — use IAS_ADMIN_TOKEN or JWT with role=admin",
        )
    return True
