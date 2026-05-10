"""
Bulk ZIP export for audit cases (Phase 5).
"""
from __future__ import annotations

import json
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Optional
from uuid import uuid4

from .db import get_case, get_results_for_case, list_cases
from .report_generator import generate_audit_report_pdf


def _case_blob(case_id: int) -> Optional[dict]:
    c = get_case(case_id)
    if not c:
        return None
    res = get_results_for_case(case_id)
    sec = c.get("sections_invoked")
    if isinstance(sec, str):
        try:
            sec = json.loads(sec)
        except Exception:
            sec = []
    elif not isinstance(sec, list):
        sec = []
    return {
        "case_id": case_id,
        "metadata": {
            "fir_number": c.get("fir_number"),
            "police_station": c.get("police_station"),
            "district": c.get("district"),
            "io_name": c.get("io_name"),
            "crime_type": c.get("crime_type"),
            "phase": c.get("phase"),
            "sections_invoked": sec,
        },
        "results": res,
        "compliance_score": c.get("compliance_score"),
        "confidence_score": c.get("confidence_score"),
        "risk": c.get("risk"),
        "created_at": c.get("created_at"),
    }


def build_cases_zip(
    zip_path: str | Path,
    *,
    case_ids: Optional[list[int]] = None,
    limit: int = 50,
    include_summary_pdfs: bool = True,
) -> Path:
    """
    Write a ZIP at ``zip_path`` containing ``case_{id}.json`` and optional summary PDFs.
    """
    path = Path(zip_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    if case_ids:
        ids = list(dict.fromkeys(case_ids))  # preserve order, dedupe
    else:
        rows = list_cases(limit=min(limit, 500))
        ids = [int(r["id"]) for r in rows if r.get("id") is not None]

    manifest = {
        "exported_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "case_ids": ids,
        "include_summary_pdfs": include_summary_pdfs,
    }

    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False))
        for cid in ids:
            blob = _case_blob(cid)
            if not blob:
                continue
            zf.writestr(
                f"cases/case_{cid}.json",
                json.dumps(blob, indent=2, ensure_ascii=False, default=str),
            )
            if include_summary_pdfs:
                c = get_case(cid)
                if not c:
                    continue
                results = get_results_for_case(cid)
                pdf_payload = {
                    "case_id": cid,
                    "metadata": {
                        "fir_number": c.get("fir_number"),
                        "police_station": c.get("police_station"),
                        "district": c.get("district"),
                        "crime_type": c.get("crime_type"),
                    },
                    "results": results,
                    "compliance_score": c.get("compliance_score") or 0,
                    "confidence_score": c.get("confidence_score") or 0,
                    "risk": c.get("risk") or "UNKNOWN",
                    "total_checks": len(results),
                    "passed": sum(1 for r in results if r.get("outcome") == "PASS"),
                    "failed": sum(1 for r in results if r.get("outcome") == "FAIL"),
                }
                tmp_name = f"_tmp_audit_{cid}_{datetime.now():%H%M%S}_{uuid4().hex[:8]}.pdf"
                tmp_pdf = path.parent / tmp_name
                try:
                    outp = generate_audit_report_pdf(
                        pdf_payload,
                        output_dir=str(tmp_pdf.parent),
                        filename=tmp_name,
                    )
                    if outp and Path(outp).is_file():
                        zf.write(outp, arcname=f"cases/case_{cid}_summary.pdf")
                        Path(outp).unlink(missing_ok=True)
                except Exception:
                    tmp_pdf.unlink(missing_ok=True)

    return path
