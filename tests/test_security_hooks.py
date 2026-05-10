"""security_hooks smoke."""
from pathlib import Path

from ias.security_hooks import scan_upload_if_configured


def test_scan_skipped_without_command(monkeypatch):
    monkeypatch.delenv("IAS_SCAN_COMMAND", raising=False)
    ok, detail = scan_upload_if_configured(Path(__file__))
    assert ok is True
    assert detail == "scan_skipped"
