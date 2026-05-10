"""
IAS optional authentication and RBAC for API routes.
See docs/SECURITY.md and config env: IAS_REQUIRE_AUTH, IAS_API_TOKEN, IAS_ADMIN_TOKEN, IAS_JWT_*.
"""
from __future__ import annotations

from typing import Literal, Optional

from starlette.requests import Request

Role = Literal["viewer", "supervisor", "admin"]

try:
    import jwt as pyjwt

    _HAS_JWT = True
except ImportError:
    pyjwt = None  # type: ignore
    _HAS_JWT = False


def extract_bearer(request: Request) -> Optional[str]:
    h = request.headers.get("authorization") or ""
    if h.lower().startswith("bearer "):
        return h[7:].strip() or None
    return None


def resolve_role_from_token(
    token: str,
    *,
    api_token: str,
    api_token_role: Role,
    admin_token: str,
    jwt_secret: str,
    jwt_audience: Optional[str],
) -> Optional[Role]:
    """Return role if token is valid; otherwise None."""
    if not token:
        return None

    if admin_token and token == admin_token:
        return "admin"
    if api_token and token == api_token:
        return api_token_role

    if jwt_secret and _HAS_JWT and token.count(".") == 2:
        try:
            opts = {"algorithms": ["HS256"]}
            if jwt_audience:
                opts["audience"] = jwt_audience
            payload = pyjwt.decode(token, jwt_secret, **opts)
            r = (payload.get("role") or "supervisor").lower()
            if r == "admin":
                return "admin"
            if r == "viewer":
                return "viewer"
            return "supervisor"
        except Exception:
            pass

    return None


def required_role_for_request(method: str, path: str) -> Optional[Role]:
    """
    Minimum role for this HTTP request when auth is enforced.
    None means no token required for this path/method.
    """
    if method == "OPTIONS":
        return None
    if path.startswith("/api/"):
        if method == "DELETE":
            return "admin"
        if method in ("POST", "PUT", "PATCH"):
            return "supervisor"
        if method == "GET":
            return "viewer"
    return None


def role_satisfies(min_role: Role, actual: Role) -> bool:
    order = {"viewer": 0, "supervisor": 1, "admin": 2}
    return order[actual] >= order[min_role]
