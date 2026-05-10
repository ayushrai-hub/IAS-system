"""Unit tests for auth helpers."""
from ias import auth as authz


def test_role_satisfies():
    assert authz.role_satisfies("viewer", "viewer")
    assert authz.role_satisfies("viewer", "supervisor")
    assert authz.role_satisfies("viewer", "admin")
    assert authz.role_satisfies("supervisor", "supervisor")
    assert authz.role_satisfies("supervisor", "admin")
    assert not authz.role_satisfies("supervisor", "viewer")
    assert not authz.role_satisfies("admin", "supervisor")


def test_required_role_for_request():
    assert authz.required_role_for_request("DELETE", "/api/cases/1") == "admin"
    assert authz.required_role_for_request("POST", "/api/audit") == "supervisor"
    assert authz.required_role_for_request("GET", "/api/cases") == "viewer"
    assert authz.required_role_for_request("OPTIONS", "/api/cases") is None


def test_resolve_admin_and_supervisor_tokens(monkeypatch):
    monkeypatch.delenv("JWT_SECRET", raising=False)
    r = authz.resolve_role_from_token(
        "adm-secret",
        api_token="sup-secret",
        api_token_role="supervisor",
        admin_token="adm-secret",
        jwt_secret="",
        jwt_audience=None,
    )
    assert r == "admin"
    r2 = authz.resolve_role_from_token(
        "sup-secret",
        api_token="sup-secret",
        api_token_role="supervisor",
        admin_token="adm-secret",
        jwt_secret="",
        jwt_audience=None,
    )
    assert r2 == "supervisor"
