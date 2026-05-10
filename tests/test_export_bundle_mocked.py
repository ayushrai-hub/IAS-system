"""export_bundle.build_cases_zip with mocked DB."""
import json
import zipfile
from pathlib import Path
import pytest


@pytest.fixture
def fake_case_rows():
    return [
        {
            "id": 501,
            "fir_number": "FIR-X",
            "police_station": "PS-X",
            "district": "D-X",
            "crime_type": "unknown",
            "compliance_score": 55.0,
            "confidence_score": 70.0,
            "risk": "YELLOW",
            "created_at": "2026-01-01",
        }
    ]


def test_build_cases_zip_json_only(monkeypatch, tmp_path, fake_case_rows):
    rows = fake_case_rows

    def fake_get_case(cid):
        return rows[0] if cid == 501 else None

    def fake_results(cid):
        return (
            [
                {
                    "check_id": "c1",
                    "outcome": "FAIL",
                    "title_hi": "t",
                    "reason_hi": "r",
                    "sop_number": 1,
                }
            ]
            if cid == 501
            else []
        )

    monkeypatch.setattr("ias.export_bundle.get_case", fake_get_case)
    monkeypatch.setattr("ias.export_bundle.get_results_for_case", fake_results)

    zip_path = tmp_path / "out.zip"
    from ias.export_bundle import build_cases_zip

    build_cases_zip(
        zip_path,
        case_ids=[501],
        limit=10,
        include_summary_pdfs=False,
    )

    assert zip_path.is_file()
    with zipfile.ZipFile(zip_path, "r") as zf:
        assert "manifest.json" in zf.namelist()
        assert "cases/case_501.json" in zf.namelist()
        data = json.loads(zf.read("cases/case_501.json").decode("utf-8"))
        assert data["case_id"] == 501
        assert len(data["results"]) == 1
