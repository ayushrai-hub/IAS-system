"""
Phase 5 — Render supervisory letter HTML → PDF via Playwright (Chromium).
Fallback handled in ``report_generator`` when engine ``fpdf`` or Playwright missing.
"""
from __future__ import annotations

import base64
import logging
from pathlib import Path
from typing import Any, Optional

from jinja2 import Environment, FileSystemLoader, select_autoescape

logger = logging.getLogger(__name__)

_TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"

_HAS_PW = False
try:
    from playwright.sync_api import sync_playwright

    _HAS_PW = True
except ImportError:
    sync_playwright = None  # type: ignore


def _mime_for_signature(path: Path) -> str:
    suf = path.suffix.lower()
    if suf == ".png":
        return "image/png"
    if suf in (".jpg", ".jpeg"):
        return "image/jpeg"
    return "application/octet-stream"


def signature_to_data_uri(sig_path: str | Path | None) -> Optional[str]:
    if not sig_path:
        return None
    p = Path(sig_path)
    if not p.is_file():
        return None
    try:
        data = base64.b64encode(p.read_bytes()).decode("ascii")
        return f"data:{_mime_for_signature(p)};base64,{data}"
    except OSError as e:
        logger.warning("signature read failed: %s", e)
        return None


def render_official_letter_html(prep: dict[str, Any]) -> str:
    env = Environment(
        loader=FileSystemLoader(str(_TEMPLATE_DIR)),
        autoescape=select_autoescape(["html", "xml"]),
    )
    return env.get_template("official_letter.html").render(**prep)


def write_official_letter_playwright_pdf(
    prep: dict[str, Any],
    output_dir: str,
    filename: str,
) -> str:
    """
    Writes PDF using Playwright. Returns output path or "" if unavailable / failure.
    """
    if not _HAS_PW:
        logger.info("playwright not installed — skip HTML PDF")
        return ""

    html = render_official_letter_html(prep)
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    pdf_path = out / filename

    try:
        with sync_playwright() as p:  # type: ignore[misc]
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            page.set_content(html, wait_until="load")
            page.emulate_media(media="print")
            page.pdf(
                path=str(pdf_path),
                format="A4",
                print_background=True,
                margin={"top": "16mm", "bottom": "16mm", "left": "14mm", "right": "14mm"},
            )
            browser.close()
        return str(pdf_path)
    except Exception as e:
        logger.warning("Playwright PDF failed: %s", e)
        pdf_path.unlink(missing_ok=True)
        return ""
