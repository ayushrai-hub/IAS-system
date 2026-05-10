"""API tests for ZIP export + health."""
import zipfile
from io import BytesIO

from ias import config


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert "auth" in body
    assert "rate_limit" in body


def test_export_zip_forbidden_when_auth_on_without_token(monkeypatch, client):
    monkeypatch.setattr(config, "IAS_REQUIRE_AUTH", True)
    monkeypatch.setattr(config, "IAS_ADMIN_TOKEN", "only-admin-knows")
    monkeypatch.setattr(config, "IAS_API_TOKEN", "supervisor-token")
    try:
        r = client.get("/api/export/cases-zip")
        assert r.status_code == 403
    finally:
        monkeypatch.setattr(config, "IAS_REQUIRE_AUTH", False)


def test_export_zip_ok_with_admin_bearer(monkeypatch, client):
    monkeypatch.setattr(config, "IAS_REQUIRE_AUTH", True)
    monkeypatch.setattr(config, "IAS_ADMIN_TOKEN", "adm-test-token")

    def stub_build(zip_path, **kwargs):
        with zipfile.ZipFile(zip_path, "w") as zf:
            zf.writestr("manifest.json", '{"stub":true}')
            zf.writestr("cases/case_1.json", "{}")

    import ias.main as main_mod

    monkeypatch.setattr(main_mod, "build_cases_zip", stub_build)
    try:
        r = client.get(
            "/api/export/cases-zip",
            headers={"Authorization": "Bearer adm-test-token"},
        )
        assert r.status_code == 200, r.text
        assert r.headers.get("content-type", "").startswith("application/zip")
        buf = BytesIO(r.content)
        with zipfile.ZipFile(buf, "r") as zf:
            names = zf.namelist()
            assert "manifest.json" in names
    finally:
        monkeypatch.setattr(config, "IAS_REQUIRE_AUTH", False)


def test_export_zip_open_when_auth_off(monkeypatch, client):
    monkeypatch.setattr(config, "IAS_REQUIRE_AUTH", False)

    def stub_build(zip_path, **kwargs):
        with zipfile.ZipFile(zip_path, "w") as zf:
            zf.writestr("x.txt", "ok")

    import ias.main as main_mod

    monkeypatch.setattr(main_mod, "build_cases_zip", stub_build)
    r = client.get("/api/export/cases-zip")
    assert r.status_code == 200
