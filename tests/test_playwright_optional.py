"""
Optional: HTML letter → PDF via Playwright (needs chromium).

Run: RUN_PLAYWRIGHT_TESTS=1 pytest tests/test_playwright_optional.py -v
"""
import os

import pytest

from ias.html_letter_pdf import _HAS_PW, write_official_letter_playwright_pdf


@pytest.mark.skipif(
    os.getenv("RUN_PLAYWRIGHT_TESTS") != "1",
    reason="Set RUN_PLAYWRIGHT_TESTS=1 and run playwright install chromium",
)
@pytest.mark.skipif(not _HAS_PW, reason="playwright package not installed")
def test_write_official_letter_playwright_pdf(tmp_path):
    prep = {
        "org_label": "IAS Playwright Test",
        "date_str": "10-05-2026",
        "fir": "99",
        "line_to": "PS",
        "dist_line": "",
        "to_officer": "",
        "contact": "",
        "subject": "विषय टेस्ट",
        "intro": "प्रस्तावना।",
        "remarks": "",
        "points": [
            {
                "idx": 1,
                "sop_n": 1,
                "title": "बिंदु",
                "outcome": "FAIL",
                "ai_badge": False,
                "reason": "कारण",
                "evidence": "",
            }
        ],
        "off_name": "",
        "off_desig": "",
        "sig_data_uri": None,
        "footer_note": "test",
    }
    out = write_official_letter_playwright_pdf(prep, str(tmp_path), "letter.pdf")
    assert out
    p = tmp_path / "letter.pdf"
    assert p.is_file()
    assert p.stat().st_size > 500
