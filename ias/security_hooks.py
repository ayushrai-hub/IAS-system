"""
Optional upload scanning hook (Phase 4). Safe no-op when not configured.
"""
from __future__ import annotations

import logging
import os
import subprocess
from pathlib import Path

logger = logging.getLogger(__name__)


def scan_upload_if_configured(file_path: str | Path) -> tuple[bool, str]:
    """
    Run optional AV scan. Returns (ok, detail).

    Env ``IAS_SCAN_COMMAND`` — shell template with ``{}`` or ``%s`` for path, e.g.::
        IAS_SCAN_COMMAND=clamscan --no-summary {}

    If unset, scanning is skipped (returns ok=True).
    """
    cmd_tpl = (os.getenv("IAS_SCAN_COMMAND") or "").strip()
    if not cmd_tpl:
        return True, "scan_skipped"

    path = Path(file_path)
    if not path.is_file():
        return False, "file_missing"

    try:
        if "{}" in cmd_tpl:
            cmd = cmd_tpl.format(str(path))
        elif "%s" in cmd_tpl:
            cmd = cmd_tpl % str(path)
        else:
            cmd = f"{cmd_tpl} {path}"

        proc = subprocess.run(
            cmd,
            shell=True,
            capture_output=True,
            text=True,
            timeout=120,
        )
        if proc.returncode == 0:
            return True, proc.stdout.strip()[:500] or "clean"
        logger.warning("scan_failed rc=%s err=%s", proc.returncode, proc.stderr[:300])
        return False, proc.stderr.strip()[:500] or "scan_failed"
    except subprocess.TimeoutExpired:
        return False, "scan_timeout"
    except Exception as e:
        logger.exception("scan_exception")
        return False, str(e)[:200]
