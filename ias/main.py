"""
main.py — FastAPI. All routes. SOP Checker + Samiksha + PDF reports.
"""
import json
import os
import shutil
import tempfile
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from datetime import datetime
from pydantic import BaseModel, Field
from fastapi import BackgroundTasks, Body, Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from . import config as app_config
from .config import BASE_DIR, validate_config, SARVAM_API_SUBSCRIPTION_KEY
from .db import (init_db, list_cases, get_case, get_results_for_case, delete_case,
                list_samiksha, get_samiksha, get_patterns,
                get_district_ranking, get_officer_ranking, get_samiksha_station_ranking,
                delete_samiksha, get_samiksha_failure_patterns_grouped,
                log_action)
from .graph import run_audit
from .ocr import run_ocr, _stored_filename, file_hash
from .samiksha import run_samiksha
from .models import SamikshaReport, Audit, Base
from .db import save_samiksha, SessionLocal
from .middleware_security import SecurityStackMiddleware
from .security_hooks import scan_upload_if_configured
from .deps import require_admin
from .export_bundle import build_cases_zip


@asynccontextmanager
async def lifespan(app: FastAPI):
    validate_config()
    init_db()
    print("[IAS] Ready")
    yield


app = FastAPI(
    title="IAS — Intelligent Audit System",
    version="3.0.0",
    lifespan=lifespan,
)
app.add_middleware(SecurityStackMiddleware)
app.add_middleware(CORSMiddleware, allow_origins=["*"],
                   allow_methods=["*"], allow_headers=["*"])
FRONTEND = BASE_DIR / "frontend"


class LetterPdfLetter(BaseModel):
    recipient_station: str = ""
    recipient_officer: str = ""
    contact_note: str = ""
    district_range: str = ""
    remarks: str = ""


class LetterPdfSigning(BaseModel):
    name: str = ""
    designation: str = ""


class OfficialLetterPdfRequest(BaseModel):
    include_check_ids: list[str]
    letter: LetterPdfLetter = Field(default_factory=LetterPdfLetter)
    signing_officer: LetterPdfSigning = Field(default_factory=LetterPdfSigning)


class SamikshaOfficialLetterPdfRequest(BaseModel):
    include_failure_ids: list[int]
    letter: LetterPdfLetter = Field(default_factory=LetterPdfLetter)
    signing_officer: LetterPdfSigning = Field(default_factory=LetterPdfSigning)


@app.get("/")
def index():
    f = FRONTEND / "index.html"
    return FileResponse(f) if f.exists() else JSONResponse({"error":"frontend missing"},404)

if FRONTEND.exists():
    app.mount("/static", StaticFiles(directory=FRONTEND), name="static")

@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "version": "3.0.0",
        "auth": {
            "enabled": app_config.IAS_REQUIRE_AUTH,
            "protect_reads": app_config.IAS_AUTH_PROTECT_READS,
        },
        "rate_limit": {
            "post_per_minute_per_ip": app_config.IAS_RATE_LIMIT_POST_PER_MINUTE,
        },
    }

# ── SOP CHECKER ─────────────────────────────────────────────
@app.post("/api/audit")
async def audit(file:UploadFile=File(...),
                phase:str=Form("chargesheet"),
                lang:str=Form("hi"),
                fir_number:str=Form(None),
                police_station:str=Form(None),
                district:str=Form(None),
                io_name:str=Form(None)):
    if phase not in ("fir","chargesheet"):
        raise HTTPException(400,"phase must be fir or chargesheet")
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(400,"Only PDF files accepted")

    db = SessionLocal()
    try:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = (file.filename or "document.pdf").replace(" ", "_")

        audit = Audit(
            original_filename=safe_name,
            stored_filename=f"{timestamp}_{safe_name}"
        )
        db.add(audit)
        db.commit()
        db.refresh(audit)

        audit_folder = Path(f"storage/audits/audit_{audit.id}")
        audit_folder.mkdir(parents=True, exist_ok=True)

        pdf_path = audit_folder / "original.pdf"

        with open(pdf_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        audit.audit_folder = str(audit_folder)
        db.commit()

        scan_ok, scan_detail = scan_upload_if_configured(pdf_path)
        if not scan_ok:
            shutil.rmtree(audit_folder, ignore_errors=True)
            db.delete(audit)
            db.commit()
            raise HTTPException(400, f"Upload rejected by scanner: {scan_detail}")

        # Run audit with the saved file
        report = run_audit(str(pdf_path), phase=phase, lang=lang,
                          original_filename=safe_name,
                          audit_folder=str(audit_folder))

        # Update audit status and OCR quality
        audit.status = "completed"
        if report and hasattr(report, 'ocr_quality'):
            audit.ocr_quality = report.ocr_quality or "unknown"
        db.commit()

        # Override metadata if provided by user
        if fir_number:
            report.metadata.fir_number = fir_number
        if police_station:
            report.metadata.police_station = police_station
        if district:
            report.metadata.district = district
        if io_name:
            report.metadata.io_name = io_name

        return report.model_dump(mode="json")
    except Exception as e:
        import traceback; traceback.print_exc()
        raise HTTPException(500,f"Pipeline error: {e}")
    finally:
        db.close()

@app.get("/api/cases")
def cases(limit:int=50):
    return {"cases": list_cases(limit)}

@app.get("/api/cases/{case_id}")
def case_detail(case_id:int):
    c = get_case(case_id)
    if not c: raise HTTPException(404,"Case not found")
    return {"case":c, "results":get_results_for_case(case_id)}

@app.delete("/api/cases/{case_id}")
def delete_case_route(case_id: int):
    """Delete SOP audit history row (SQLite cases + results)."""
    if not delete_case(case_id):
        raise HTTPException(404, "Case not found")
    return {"status": "deleted"}

# ── PDF Report Download ────────────────────────────────────
@app.get("/api/reports/samiksha/{samiksha_id}")
def download_samiksha_pdf(samiksha_id: int):
    """Download Samiksha PDF report by samiksha_id."""
    from .report_generator import generate_samiksha_report_pdf
    s = get_samiksha(samiksha_id)
    if not s:
        raise HTTPException(404, "Samiksha report not found")

    report_dict = dict(s)
    if "failures" in report_dict:
        report_dict["failures"] = list(report_dict["failures"])

    pdf_path = generate_samiksha_report_pdf(report_dict, filename=f"samiksha_{samiksha_id}.pdf")
    if not pdf_path:
        raise HTTPException(500, "PDF generation failed")
    return FileResponse(pdf_path, media_type="application/pdf",
                        filename=f"samiksha_report_{samiksha_id}.pdf")

@app.get("/api/reports/audit/{case_id}")
def download_audit_pdf(case_id: int):
    """Download Audit PDF report by case_id."""
    from .report_generator import generate_audit_report_pdf
    c = get_case(case_id)
    if not c:
        raise HTTPException(404, "Case not found")

    results = get_results_for_case(case_id)
    c["results"] = results

    pdf_path = generate_audit_report_pdf(c, filename=f"audit_{case_id}.pdf")
    if not pdf_path:
        raise HTTPException(500, "PDF generation failed")
    return FileResponse(pdf_path, media_type="application/pdf",
                        filename=f"audit_report_{case_id}.pdf")


@app.post("/api/reports/audit/{case_id}/official-letter-pdf")
def download_audit_official_letter_pdf(case_id: int, body: OfficialLetterPdfRequest):
    """PDF: supervisory memo — only supervisor-selected SOP rows (see docs/API.md)."""
    from .report_generator import generate_audit_official_letter_pdf

    if not body.include_check_ids:
        raise HTTPException(400, "include_check_ids must include at least one check_id")

    c = get_case(case_id)
    if not c:
        raise HTTPException(404, "Case not found")

    results = get_results_for_case(case_id)
    known = {str(r.get("check_id")) for r in results if r.get("check_id")}
    missing = [x for x in body.include_check_ids if str(x) not in known]
    if missing:
        raise HTTPException(
            400,
            f"Unknown check_id(s) for this case: {missing[:5]}",
        )

    sec = c.get("sections_invoked")
    if isinstance(sec, str):
        try:
            sec = json.loads(sec)
        except Exception:
            sec = []
    elif not isinstance(sec, list):
        sec = []

    report_blob = {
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
        "results": results,
        "compliance_score": c.get("compliance_score") or 0,
        "risk": c.get("risk"),
    }

    letter_d = body.letter.model_dump()
    signing_d = body.signing_officer.model_dump()

    pdf_path = generate_audit_official_letter_pdf(
        report_blob,
        letter_d,
        signing_d,
        include_check_ids=body.include_check_ids,
        filename=f"audit_official_letter_{case_id}.pdf",
    )
    if not pdf_path:
        raise HTTPException(500, "Official letter PDF generation failed")
    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=f"IAS_official_letter_{case_id}.pdf",
    )


@app.post("/api/reports/samiksha/{sid}/official-letter-pdf")
def download_samiksha_official_letter_pdf(sid: int, body: SamikshaOfficialLetterPdfRequest):
    """Supervisory memo from Samiksha — only supervisor-selected failure row ids."""
    from .report_generator import generate_samiksha_official_letter_pdf

    if not body.include_failure_ids:
        raise HTTPException(400, "include_failure_ids must include at least one failure row id")

    row = get_samiksha(sid)
    if not row:
        raise HTTPException(404, "Samiksha report not found")

    known = {int(f["id"]) for f in (row.get("failures") or []) if f.get("id") is not None}
    missing = [x for x in body.include_failure_ids if int(x) not in known]
    if missing:
        raise HTTPException(
            400,
            f"Unknown failure id(s) for this Samiksha case: {missing[:8]}",
        )

    letter_d = body.letter.model_dump()
    signing_d = body.signing_officer.model_dump()

    pdf_path = generate_samiksha_official_letter_pdf(
        row,
        letter_d,
        signing_d,
        include_failure_ids=body.include_failure_ids,
        filename=f"samiksha_official_letter_{sid}.pdf",
    )
    if not pdf_path:
        raise HTTPException(500, "Official letter PDF generation failed")
    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=f"IAS_samiksha_letter_{sid}.pdf",
    )


@app.post("/api/generate-hindi-report")
async def generate_hindi_report(payload: dict = Body(...)):
    """
    Hindi audit DOCX from supervisor-selected checkpoints only.

    Required: ``selected_checks`` — non-empty array of check objects (ticked rows).
    Optional metadata: ``fir``, ``station``, ``district``, ``score``, ``confidence``, ``date``.

    Do not rely on server-side re-fetch of full audit results; the Node generator
    splits ``selected_checks`` into FAIL (क) vs CANNOT_VERIFY / INSUFFICIENT_DATA (ख).
    """
    import subprocess, json, re, uuid
    from datetime import datetime

    selected = payload.get("selected_checks")
    if not isinstance(selected, list) or len(selected) == 0:
        raise HTTPException(
            status_code=400,
            detail="कृपया कम से कम एक बिंदु चुनें।",
        )

    def _safe_fn_part(val: object) -> str:
        s = str(val or "").strip()
        if not s:
            return "unknown"
        cleaned = re.sub(r"[^\w\-\.]", "_", s)[:60]
        return cleaned or "unknown"

    fir_part = _safe_fn_part(payload.get("fir"))
    date_part = datetime.now().strftime("%Y-%m-%d")
    download_filename = f"IAS_Audit_Report_{fir_part}_{date_part}.docx"

    repo_root = BASE_DIR
    # Absolute path: Node runs with cwd=hindi_report, so relative storage/reports would break.
    output_dir = repo_root / "storage" / "reports"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_filename = f"hindi_audit_report_{uuid.uuid4().hex[:12]}.docx"
    output_abs = (output_dir / output_filename).resolve()

    req_data = dict(payload)
    req_data["outputPath"] = str(output_abs)

    script_path = repo_root / "hindi_report" / "generateHindiAuditReport.js"
    if not script_path.exists():
        raise HTTPException(500, f"Generator script not found at {script_path}")

    try:
        proc = subprocess.run(
            ["node", str(script_path)],
            input=json.dumps(req_data, ensure_ascii=False),
            capture_output=True,
            text=True,
            timeout=30,
            cwd=str(script_path.parent),
        )
        
        if proc.returncode != 0:
            error_msg = proc.stderr.strip() or "Unknown error"
            raise HTTPException(500, f"DOCX generation failed: {error_msg}")
        
        output_file = output_abs
        if not output_file.exists():
            raise HTTPException(500, "DOCX file was not created")
        
        return FileResponse(
            str(output_file),
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            filename=download_filename,
        )
    except subprocess.TimeoutExpired:
        raise HTTPException(500, "DOCX generation timed out")
    except FileNotFoundError:
        raise HTTPException(500, "Node.js not found. Ensure node is installed.")
    except Exception as e:
        import traceback; traceback.print_exc()
        raise HTTPException(500, f"Failed to generate Hindi report: {e}")


@app.post("/api/generate-hindi-samiksha-report")
async def generate_hindi_samiksha_report(payload: dict = Body(...)):
    """
    Hindi Samiksha DOCX — same Word layout as audit report (Mangal, meta table, bullets).
    Requires non-empty ``selected_failures`` (supervisor-ticked rows from judgment analysis).
    """
    import re
    import subprocess
    import json

    selected = payload.get("selected_failures")
    if selected is None:
        selected = []
    if not isinstance(selected, list):
        raise HTTPException(
            status_code=400,
            detail="selected_failures must be a JSON array (may be empty for metadata-only DOCX).",
        )

    def _safe_fn_part(val: object) -> str:
        s = str(val or "").strip()
        if not s:
            return "unknown"
        cleaned = re.sub(r"[^\w\-\.]", "_", s)[:60]
        return cleaned or "unknown"

    fir_part = _safe_fn_part(payload.get("fir") or payload.get("case_id_court"))
    date_part = datetime.now().strftime("%Y-%m-%d")
    download_filename = f"IAS_Samiksha_Report_{fir_part}_{date_part}.docx"

    repo_root = BASE_DIR
    output_dir = repo_root / "storage" / "reports"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_filename = f"hindi_samiksha_report_{uuid.uuid4().hex[:12]}.docx"
    output_abs = (output_dir / output_filename).resolve()

    req_data = dict(payload)
    req_data["outputPath"] = str(output_abs)

    script_path = repo_root / "hindi_report" / "generateHindiSamikshaReport.js"
    if not script_path.exists():
        raise HTTPException(500, f"Generator script not found at {script_path}")

    try:
        proc = subprocess.run(
            ["node", str(script_path)],
            input=json.dumps(req_data, ensure_ascii=False),
            capture_output=True,
            text=True,
            timeout=60,
            cwd=str(script_path.parent),
        )
        if proc.returncode != 0:
            error_msg = proc.stderr.strip() or proc.stdout.strip() or "Unknown error"
            raise HTTPException(500, f"Samiksha DOCX generation failed: {error_msg}")
        if not output_abs.exists():
            raise HTTPException(500, "DOCX file was not created")
        return FileResponse(
            str(output_abs),
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            filename=download_filename,
        )
    except subprocess.TimeoutExpired:
        raise HTTPException(500, "Samiksha DOCX generation timed out")
    except FileNotFoundError:
        raise HTTPException(500, "Node.js not found. Ensure node is installed.")
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(500, f"Failed to generate Samiksha Hindi report: {e}")


# ── SAMIKSHA ─────────────────────────────────────────────────
JUDGMENT_PASTE_MAX_CHARS = 400_000


@app.post("/api/samiksha")
async def samiksha_upload(
    file:UploadFile=File(...),
    lang:str=Form("hi"),
    generate_mail:str=Form("false"),
    area:str=Form(None),
    judgment_paste: str = Form(None),
):
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(400,"Only PDF files accepted")

    db = SessionLocal()
    try:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = (file.filename or "document.pdf").replace(" ", "_")

        audit = Audit(
            original_filename=safe_name,
            stored_filename=f"{timestamp}_{safe_name}"
        )
        db.add(audit)
        db.commit()
        db.refresh(audit)

        audit_folder = Path(f"storage/audits/audit_{audit.id}")
        audit_folder.mkdir(parents=True, exist_ok=True)

        pdf_path = audit_folder / "original.pdf"

        with open(pdf_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        audit.audit_folder = str(audit_folder)
        audit.status = "processing"
        db.commit()

        scan_ok, scan_detail = scan_upload_if_configured(pdf_path)
        if not scan_ok:
            shutil.rmtree(audit_folder, ignore_errors=True)
            db.delete(audit)
            db.commit()
            raise HTTPException(400, f"Upload rejected by scanner: {scan_detail}")

        ocr_result = run_ocr(str(pdf_path), original_filename=safe_name, audit_folder=str(audit_folder))
        ocr_clean_base = (ocr_result.get("clean_text") or "").strip()
        paste_raw = (judgment_paste or "").strip()
        if len(paste_raw) > JUDGMENT_PASTE_MAX_CHARS:
            raise HTTPException(
                400,
                f"Pasted judgment text too long (max {JUDGMENT_PASTE_MAX_CHARS} characters).",
            )

        if paste_raw:
            sep = (
                "\n\n——— [न्यायालय निर्णय — पूरक पाठ / supplementary pasted judgment] ———\n\n"
            )
            clean_text = (
                (ocr_clean_base + sep + paste_raw).strip() if ocr_clean_base else paste_raw
            )
        else:
            clean_text = ocr_clean_base

        pdf_text_chars = len(ocr_clean_base)
        paste_len = len(paste_raw)
        paste_substantial = paste_len >= 80

        ocr_warning = None
        partial_analysis = False

        if len(clean_text) < 20:
            partial_analysis = True
            ocr_warning = (
                "Not enough text for AI analysis (PDF + optional paste under 20 characters). "
                "Paste the operative judgment (especially निर्णय section) in **नई समीक्षा** "
                "under the PDF upload, or configure OCR (SARVAM_API_SUBSCRIPTION_KEY for scans)."
                "\n\nविश्लेषण हेतु अपर्याप्त पाठ। निर्णय अंश नीचे चिपकाएँ या Sarvam OCR सेट करें।"
            )
        elif pdf_text_chars < 80 and paste_substantial and len(clean_text) >= 80:
            partial_analysis = False
            ocr_warning = (
                "PDF text extraction was weak or empty; AI analysis used the judgment excerpt you pasted "
                "with the upload (नई समीक्षा)."
                "\n\nपीडीएफ से पाठ कम/खाली था; विश्लेषण आपके चिपकाए गए निर्णय अंश पर चला।"
            )
        elif len(clean_text) < 80:
            partial_analysis = True
            ocr_warning = (
                "Very little text for analysis; court findings and metadata may be incomplete. "
                "Paste the judgment operative portion below the upload, use a higher-resolution scan, "
                "or confirm SARVAM_API_SUBSCRIPTION_KEY."
                "\n\nपाठ बहुत कम — निर्णय अंश चिपकाएँ या बेहतर स्कैन / Sarvam कुंजी जाँचें।"
            )
            if not (SARVAM_API_SUBSCRIPTION_KEY or "").strip():
                ocr_warning += (
                    "\n\nSarvam API key missing (SARVAM_API_SUBSCRIPTION_KEY). "
                    "Scanned judgment PDFs need Sarvam Document Intelligence when no text layer exists."
                    "\n\nSarvam कुंजी सेट नहीं — यदि PDF में टेक्स्ट लेयर नहीं है तो Sarvam OCR आवश्यक है।"
                )
        elif pdf_text_chars < 80:
            partial_analysis = True
            ocr_warning = (
                "Very little text was extracted from this PDF (OCR). "
                "Court findings and metadata may be incomplete. "
                "Paste judgment text below the upload or try another PDF export."
                "\n\nपीडीएफ OCR से पाठ बहुत कम — निर्णय अंश चिपकाएँ या अन्य PDF आज़माएँ।"
            )
            if not (SARVAM_API_SUBSCRIPTION_KEY or "").strip():
                ocr_warning += (
                    "\n\nSarvam API key missing (SARVAM_API_SUBSCRIPTION_KEY). "
                    "Scanned judgment PDFs need Sarvam Document Intelligence when no text layer exists."
                    "\n\nSarvam कुंजी सेट नहीं — यदि PDF में टेक्स्ट लेयर नहीं है तो Sarvam OCR आवश्यक है।"
                )

        qm = ocr_result.get("quality_metrics") or {}
        hi_ratio = float(qm.get("hindi_char_ratio") or 0)
        if pdf_text_chars >= 200 and hi_ratio < 0.035:
            hint_hi = (
                "न्यायालय निर्णय (हिंदी) OCR: देवनागरी अनुपात निम्न है। "
                "आलोचनात्मक अंश अधूरे हो सकते हैं — उच्च DPI स्कैन अनुशंसित।"
            )
            hint_en = (
                "Judgment Hindi OCR: low Devanagari ratio in extracted text; "
                "court criticism passages may be incomplete — prefer a higher-DPI scan."
            )
            ocr_warning = (ocr_warning + "\n\n" if ocr_warning else "") + hint_hi + "\n" + hint_en

        # Save OCR quality to database
        audit.ocr_quality = ocr_result.get("quality", "unknown")
        audit.ocr_warning = ocr_warning
        audit.partial_analysis = partial_analysis
        db.commit()

        do_mail = generate_mail.lower() in ("true", "1", "yes")
        ocr_quality = ocr_result.get("quality", "good")
        report = run_samiksha(clean_text, lang=lang, generate_mail=do_mail,
                             ocr_quality=ocr_quality,
                             partial_analysis=partial_analysis)
        if area and str(area).strip():
            report.area = str(area).strip()
        sid = save_samiksha(report)

        try:
            ai_blob = {
                "samiksha_id": sid,
                "audit_id": audit.id,
                "structured_ai_raw": report.structured_ai_raw,
                "failures": [f.model_dump(mode="json") for f in report.failures],
                "metadata": {
                    "case_id_court": report.case_id_court,
                    "cnr": report.cnr,
                    "court_name": report.court_name,
                    "judge_name": report.judge_name,
                    "accused_name": report.accused_name,
                    "judgment_date": report.judgment_date,
                    "fir_number": report.fir_number,
                    "police_station": report.police_station,
                    "district": report.district,
                    "risk_band": report.risk_band,
                },
            }
            (audit_folder / "samiksha_ai.json").write_text(
                json.dumps(ai_blob, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception as e:
            log_action("report", "WARN", f"samiksha_ai.json: {e}")

        # Generate PDF report
        pdf_report_path = None
        try:
            from .report_generator import generate_samiksha_report_pdf
            report_dict = report.model_dump(mode="json")
            report_dict["ocr_warning"] = ocr_warning
            report_dict["partial_analysis"] = partial_analysis
            report_dict["ocr_quality"] = ocr_quality
            pdf_report_path = generate_samiksha_report_pdf(
                report_dict, output_dir=str(audit_folder),
                filename=f"samiksha_report_{sid}.pdf"
            )
        except Exception as e:
            log_action("report", "ERROR", f"samiksha PDF: {e}")

        audit.status = "completed"
        db.commit()

        stored = get_samiksha(sid)
        result = dict(stored) if stored else {}
        fails = []
        for f in result.get("failures") or []:
            fd = dict(f)
            if "include_in_report" in fd:
                fd["include_in_report"] = bool(fd["include_in_report"])
            fails.append(fd)
        result["failures"] = fails
        result["samiksha_id"] = sid
        result["audit_id"] = audit.id
        result["pdf_report_path"] = pdf_report_path
        result["ocr_quality"] = ocr_result.get("quality", "unknown")
        result["ocr_quality_reason"] = ocr_result.get("quality_reason", "unknown")
        result["ocr_quality_metrics"] = qm
        result["ocr_used"] = ocr_result.get("ocr_used", False)
        result["ocr_char_count"] = len(clean_text)
        result["pdf_text_char_count"] = pdf_text_chars
        result["judgment_paste_chars"] = paste_len
        result["judgment_paste_used"] = bool(paste_raw)
        result["ocr_warning"] = ocr_warning
        result["partial_analysis"] = partial_analysis
        result["draft_mail_hi"] = report.draft_mail_hi
        result["draft_mail_en"] = report.draft_mail_en
        result["confidence_score"] = report.confidence_score
        result["sop_failure_mapping"] = report.sop_failure_mapping
        result["structured_ai_raw"] = report.structured_ai_raw
        result["failures_count"] = len(fails)
        return result
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        import traceback; traceback.print_exc()
        raise HTTPException(500, f"Samiksha error: {e}")
    finally:
        db.close()

@app.get("/api/samiksha")
def samiksha_list(limit:int=50):
    return {"reports": list_samiksha(limit)}

@app.get("/api/samiksha/{sid}")
def samiksha_detail(sid:int):
    s = get_samiksha(sid)
    if not s: raise HTTPException(404,"Samiksha report not found")
    fails_norm = []
    for f in s.get("failures") or []:
        fd = dict(f)
        fd["include_in_report"] = bool(fd.get("include_in_report", 1))
        fails_norm.append(fd)
    s["failures"] = fails_norm
    s["failures_count"] = len(fails_norm)
    s["samiksha_id"] = sid
    return s


@app.delete("/api/samiksha/{sid}")
def samiksha_delete(sid: int):
    if not delete_samiksha(sid):
        raise HTTPException(404, "Samiksha report not found")
    return {"ok": True}


@app.get("/api/patterns")
def patterns(min_count:int=2):
    return {"patterns": get_patterns(min_count)}


@app.get("/api/samiksha/patterns/by-category")
def samiksha_patterns_by_category():
    """Failure_code frequencies grouped by category (all Samiksha cases)."""
    return get_samiksha_failure_patterns_grouped()

@app.get("/api/ranking")
def ranking():
    return {"districts": get_district_ranking(),
            "officers":  get_officer_ranking(min_cases=3)}


@app.get("/api/ranking/samiksha")
def ranking_samiksha(limit: int = 40):
    return {"units": get_samiksha_station_ranking(limit)}


@app.get("/api/export/cases-zip")
def export_cases_zip(
    background_tasks: BackgroundTasks,
    case_ids: str | None = None,
    limit: int = 50,
    include_pdfs: bool = True,
    _: bool = Depends(require_admin),
):
    """
    ZIP bundle of audit cases (JSON + optional FPDF summary per case).
    **Admin only** when ``IAS_REQUIRE_AUTH=true`` (uses ``IAS_ADMIN_TOKEN`` or JWT role admin).
    """
    parsed = None
    if case_ids:
        parsed = []
        for part in case_ids.split(","):
            p = part.strip()
            if p.isdigit():
                parsed.append(int(p))
        if not parsed:
            parsed = None
    fd, tmp_path = tempfile.mkstemp(suffix=".zip")
    os.close(fd)
    try:
        build_cases_zip(
            tmp_path,
            case_ids=parsed,
            limit=min(max(limit, 1), 500),
            include_summary_pdfs=include_pdfs,
        )
    except Exception as e:
        Path(tmp_path).unlink(missing_ok=True)
        raise HTTPException(500, f"Export failed: {e}") from e

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")

    def _unlink():
        Path(tmp_path).unlink(missing_ok=True)

    background_tasks.add_task(_unlink)
    return FileResponse(
        tmp_path,
        filename=f"IAS_cases_export_{ts}.zip",
        media_type="application/zip",
    )


@app.delete("/api/audit/{audit_id}")
def delete_audit(audit_id: int):
    from fastapi import HTTPException
    import shutil
    from pathlib import Path

    db = SessionLocal()
    try:
        audit = db.query(Audit).filter(Audit.id == audit_id).first()

        if not audit:
            raise HTTPException(status_code=404, detail="Audit not found")

        folder = Path(audit.audit_folder)
        if folder.exists():
            shutil.rmtree(folder)

        db.delete(audit)
        db.commit()

        return {"status": "deleted"}
    finally:
        db.close()