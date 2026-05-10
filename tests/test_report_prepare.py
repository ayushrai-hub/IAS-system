"""Official letter preparation + HTML render."""
from ias.html_letter_pdf import render_official_letter_html
from ias.report_generator import prepare_official_letter_bundle


def test_prepare_official_letter_bundle_minimal():
    report_data = {
        "case_id": 99,
        "metadata": {
            "fir_number": "42/2024",
            "police_station": "थाना परीक्षण",
            "district": "जिला A",
        },
        "results": [
            {
                "check_id": "CHK_T1",
                "title_hi": "चेक शीर्षक",
                "title_en": "Check title",
                "outcome": "FAIL",
                "sop_number": 7,
                "reason_hi": "कारण पाठ",
                "evidence_snippet": "साक्ष्य",
                "ai_reviewed": True,
            },
        ],
    }
    letter = {
        "recipient_station": "गंतव्य थाना",
        "recipient_officer": "IO नाम",
        "district_range": "रेंज 1",
        "remarks": "टिप्पणी पंक्ति",
    }
    prep = prepare_official_letter_bundle(
        report_data,
        letter,
        {"name": "अधिकारी", "designation": "पद"},
        ["CHK_T1"],
        None,
    )
    assert prep is not None
    assert len(prep["points"]) == 1
    assert prep["points"][0]["ai_badge"] is True
    assert "CHK_T1" not in prep  # internal
    assert "_picked" in prep


def test_prepare_returns_none_empty_ids():
    prep = prepare_official_letter_bundle({}, {}, None, [], None)
    assert prep is None


def test_render_official_letter_html_smoke():
    prep = {
        "org_label": "IAS Test",
        "date_str": "01-01-2026",
        "fir": "1",
        "line_to": "PS",
        "dist_line": "D",
        "to_officer": "IO",
        "contact": "",
        "subject": "विषय परीक्षण",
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
        "off_name": "नाम",
        "off_desig": "पद",
        "sig_data_uri": None,
        "footer_note": "footer",
    }
    html = render_official_letter_html(prep)
    assert "विषय परीक्षण" in html
    assert "बिंदु" in html
