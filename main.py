"""
main.py — FastAPI. All routes. SOP Checker + Samiksha.
"""
import shutil, uuid
from pathlib import Path
from datetime import datetime
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from config import UPLOAD_DIR, validate_config
from db import (init_db, list_cases, get_case, get_results_for_case,
                list_samiksha, get_samiksha, get_patterns,
                get_district_ranking, get_officer_ranking, log_action)
from graph import run_audit
from ocr import run_ocr, _stored_filename, file_hash
from samiksha import run_samiksha
from models import SamikshaReport, Audit, Base
from db import save_samiksha, SessionLocal

app = FastAPI(title="IAS — Intelligent Audit System", version="3.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"],
                   allow_methods=["*"], allow_headers=["*"])
FRONTEND = Path(__file__).parent / "frontend"

@app.on_event("startup")
def startup():
    validate_config()
    init_db()
    print("[IAS] Ready")

@app.get("/")
def index():
    f = FRONTEND / "index.html"
    return FileResponse(f) if f.exists() else JSONResponse({"error":"frontend missing"},404)

if FRONTEND.exists():
    app.mount("/static", StaticFiles(directory=FRONTEND), name="static")

@app.get("/api/health")
def health():
    return {"status":"ok","version":"3.0.0"}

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

    # 🔥 NEW: Create audit record and folder structure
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

# ── SAMIKSHA ─────────────────────────────────────────────────
@app.post("/api/samiksha")
async def samiksha_upload(
    file:UploadFile=File(...),
    lang:str=Form("hi"),
    generate_mail:str=Form("false")
):
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(400,"Only PDF files accepted")

    # 🔥 NEW: Create audit record and folder structure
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

        ocr_result = run_ocr(str(pdf_path), original_filename=safe_name, audit_folder=str(audit_folder))
        clean_text = ocr_result.get("clean_text", "")

        ocr_warning = None
        partial_analysis = False

        if not clean_text or len(clean_text.strip()) < 10:
            partial_analysis = True
            ocr_warning = (
                "Low OCR confidence detected. "
                "Partial judgment analysis generated."
            )
            # DO NOT FAIL
            # DO NOT RETURN
            # DO NOT RAISE EXCEPTION
            clean_text = clean_text or ""
            # fallback minimal extraction
            clean_text += "\n partial judgement detected "

        # Save OCR quality to database
        audit.ocr_quality = ocr_result.get("quality", "unknown")
        audit.ocr_warning = ocr_warning
        audit.partial_analysis = partial_analysis
        db.commit()

        do_mail = generate_mail.lower() in ("true", "1", "yes")
        ocr_quality = ocr_result.get("quality", "good")
        report = run_samiksha(clean_text, lang=lang, generate_mail=do_mail, ocr_quality=ocr_quality, partial_analysis=partial_analysis)
        sid = save_samiksha(report)

        audit.status = "completed"
        db.commit()

        result = report.model_dump(mode="json")
        result["samiksha_id"] = sid
        result["audit_id"] = audit.id
        result["ocr_quality"] = ocr_result.get("quality", "unknown")
        result["ocr_quality_reason"] = ocr_result.get("reason", "unknown")
        result["ocr_warning"] = ocr_warning
        result["partial_analysis"] = partial_analysis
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
    return s

@app.get("/api/patterns")
def patterns(min_count:int=2):
    return {"patterns": get_patterns(min_count)}

@app.get("/api/ranking")
def ranking():
    return {"districts": get_district_ranking(),
            "officers":  get_officer_ranking(min_cases=3)}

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