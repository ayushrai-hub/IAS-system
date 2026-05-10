"""
Rate limiting + optional auth middleware (IMPLEMENTATION_PHASES 3–4).
"""
from __future__ import annotations

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from . import auth as authz
from . import rate_limit


def _public_route(request: Request) -> bool:
    """Paths that never require a Bearer token."""
    from . import config as cfg

    method = request.method
    path = request.url.path

    if method == "OPTIONS":
        return True
    if method == "HEAD" and path == "/api/health":
        return True
    if path == "/" or path.startswith("/static"):
        return True
    if path in ("/docs", "/openapi.json", "/redoc"):
        return True
    if path.startswith("/docs") or path.startswith("/redoc"):
        return True
    if path == "/api/health":
        return True
    if method == "GET" and path.startswith("/api/") and not cfg.IAS_AUTH_PROTECT_READS:
        return True
    return False


class SecurityStackMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        from . import config as cfg

        if cfg.IAS_RATE_LIMIT_POST_PER_MINUTE > 0 and rate_limit.rate_limit_exceeded(
            request,
            max_per_minute=cfg.IAS_RATE_LIMIT_POST_PER_MINUTE,
        ):
            return JSONResponse(
                {"detail": "Too many requests — slow down POST uploads."},
                status_code=429,
            )

        if not cfg.IAS_REQUIRE_AUTH or _public_route(request):
            return await call_next(request)

        token = authz.extract_bearer(request)
        role = None
        if token:
            role = authz.resolve_role_from_token(
                token,
                api_token=cfg.IAS_API_TOKEN,
                api_token_role=cfg.IAS_API_TOKEN_ROLE_PARSED,
                admin_token=cfg.IAS_ADMIN_TOKEN,
                jwt_secret=cfg.IAS_JWT_SECRET,
                jwt_audience=cfg.IAS_JWT_AUDIENCE,
            )

        path = request.url.path
        method = request.method
        min_need = authz.required_role_for_request(method, path)

        if min_need is None:
            return await call_next(request)

        if role is None:
            return JSONResponse(
                {"detail": "Authentication required — send Authorization: Bearer <token>"},
                status_code=401,
            )

        if not authz.role_satisfies(min_need, role):
            return JSONResponse(
                {"detail": f"Insufficient role — need at least {min_need}"},
                status_code=403,
            )

        return await call_next(request)
