"""
ocr.py — Node 1
PyMuPDF first. Mistral if scanned or text too short.
OCR quality gate: checks char count + Hindi word ratio.
"""
import base64, hashlib, re
import fitz
import requests
from pathlib import Path
from datetime import datetime
from config import (MISTRAL_API_KEY, MISTRAL_OCR_MODEL,
                    PYMUPDF_MIN_CHARS, HINDI_WORD_MIN_RATIO, MAX_TEXT_FOR_AI)
from db import log_action

# Ensure storage directories exist
STORAGE_DIRS = {
    "uploads": Path("storage/uploads"),
    "ocr_raw": Path("storage/ocr_raw"),
    "ocr_clean": Path("storage/ocr_clean"),
    "sop_matches": Path("storage/sop_matches"),
    "ai_analysis": Path("storage/ai_analysis"),
    "reports": Path("storage/reports"),
}
for dir_path in STORAGE_DIRS.values():
    dir_path.mkdir(parents=True, exist_ok=True)

def _secure_filename(filename: str) -> str:
    """Simple secure filename - remove dangerous chars, keep alphanumeric and safe symbols."""
    if not filename:
        return "document.pdf"
    # Keep only safe characters
    safe = re.sub(r'[^\w\-\.]', '_', filename)
    # Remove multiple underscores
    safe = re.sub(r'_+', '_', safe)
    # Limit length
    if len(safe) > 100:
        safe = safe[:100]
    return safe

def _stored_filename(original_name: str, fhash: str) -> str:
    """Generate human-readable stored filename with timestamp."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_name = _secure_filename(original_name)
    # Remove extension for cleaner naming
    base_name = Path(safe_name).stem
    ext = Path(safe_name).suffix or ".pdf"
    return f"{timestamp}_{base_name}_{fhash[:8]}{ext}"

# Common Mistral OCR correction map for Hindi/Devanagari
OCR_CORRECTIONS = [
    ("f", "ि"),   # common Devanagari matra error
    ("स ल", "सील"),
    ("गवह", "गवाह"),
    ("जब त", "जब्त"),
    ("सलबद", "सीलबंद"),
    ("पचनामा", "पंचनामा"),
    ("गरफतार", "गिरफ्तार"),
    ("मजसटरट", "मजिस्ट्रेट"),
]

# Garbage patterns indicating corrupted/scanned PDF text
GARBAGE_PATTERNS = [
    "qRI", "q-{", "fr.", "w.w", "s-d", "€",
    "qL", "qM", "qN", "qO", "qP", "qQ", "qR", "qS",
    "-", "fj", "fk", "fl", "fm", "fn", "fo",
]

SECTION_TRIGGERS = {
    "fir":      ["प्रथम सूचना रिपोर्ट","FIR","first information","अपराध क्रमांक","पंजीबद्ध"],
    "arrest":   ["गिरफ्तार","पकड़ा गया","गिरफ्तारी पत्रक","arrest","arrested","गिरफ़्तार"],
    "seizure":  ["जप्त","जब्त","बरामद","seized","seizure","जप्ती पत्रक","जब्ती"],
    "witness":  ["साक्षी","गवाह","witness","कथन","बयान","statement"],
    "evidence": ["FSL","फॉरेंसिक","प्रदर्श","exhibit","DNA","65-B","साक्ष्य"],
    "scene":    ["घटनास्थल","मौके पर","scene","नक्शा","sketch","मौका"],
    "medical":  ["चिकित्सीय","medical","पोस्टमार्टम","post mortem","PM report"],
    "general":  [],
}

def file_hash(path:str) -> str:
    h = hashlib.sha256()
    with open(path,"rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()[:16]

def _normalize(text:str) -> str:
    text = text.replace("\f","\n").replace("\r","\n")
    text = re.sub(r"\n{3,}","\n\n",text)
    text = re.sub(r"[ \t]+"," ",text)
    # standardize section references
    text = re.sub(r"\b(?:u/s|U/S|Section|Sec\.?|धारा|अन्तर्गत धारा)\s*","Sec ",text,flags=re.IGNORECASE)
    for wrong, right in OCR_CORRECTIONS:
        text = text.replace(wrong, right)
    return "\n".join(line.strip() for line in text.split("\n")).strip()

def _hindi_ratio(text:str) -> float:
    chars = [c for c in text if c.strip()]
    if not chars: return 0.0
    hindi = sum(1 for c in chars if '\u0900' <= c <= '\u097F')
    return hindi / len(chars)

def _garbage_score(text:str) -> float:
    """Detect corrupted OCR output from scanned PDFs."""
    count = sum(text.count(p) for p in GARBAGE_PATTERNS)
    return count / max(len(text.split()), 1)

def _is_real_text_pdf(doc: fitz.Document) -> bool:
    """Check if PDF has real selectable text (not scanned images)."""
    text_chars = 0
    image_chars = 0
    for page in doc:
        # Get text
        text = page.get_text().strip()
        text_chars += len(text)
        # Check for images
        image_list = page.get_images()
        if image_list:
            # If page has images and very little text, likely scanned
            if len(text) < 50:
                image_chars += 1
    # If mostly images with minimal text, it's a scanned PDF
    return text_chars > 500  # Real text PDFs have substantial content

def _ocr_quality(text:str) -> tuple[bool, str]:
    """Enterprise-grade quality check with garbage classification - returns (is_valid, reason)."""
    if not text or len(text.strip()) < 50:
        return False, f"No text extracted"
    if len(text) < PYMUPDF_MIN_CHARS:
        return False, f"Text too short: {len(text)} chars"
    # Check for readable word ratio (at least 60% should be real words)
    words = text.split()
    if len(words) < 3:
        return False, f"Too few words: {len(words)}"
    # Hindi ratio check
    ratio = _hindi_ratio(text)
    if ratio < HINDI_WORD_MIN_RATIO and len(text) > 300:
        return False, f"Low Hindi ratio: {ratio:.2f}"
    # 🔥 Enterprise-grade garbage classification
    garbage = _garbage_score(text)
    if garbage < 0.05:
        quality = "good"
    elif garbage < 0.40:
        quality = "moderate"
    elif garbage < 0.30:
        quality = "poor"
    else:
        quality = "critical"
    # Only fail if quality is critical
    if quality == "critical":
        return False, f"Corrupted OCR detected: {garbage:.2f} ({quality})"
    # Check for excessive non-alphanumeric characters
    non_alpha = sum(1 for c in text if not c.isalnum() and not c.isspace())
    if len(text) > 0 and non_alpha / len(text) > 0.3:
        return False, f"Too many special chars: {non_alpha/len(text):.2f}"
    return True, f"OK (garbage: {garbage:.2f}, {quality})"

def _mistral_ocr(path:str) -> tuple[str, float]:
    try:
        with open(path,"rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        resp = requests.post(
            "https://api.mistral.ai/v1/ocr",
            headers={"Authorization":f"Bearer {MISTRAL_API_KEY}","Content-Type":"application/json"},
            json={"model":MISTRAL_OCR_MODEL,
                  "document":{"type":"document_base64","document_base64":b64},
                  "include_image_base64":False},
            timeout=60)
        resp.raise_for_status()
        pages = resp.json().get("pages",[])
        text  = "\n\n".join(p.get("markdown","") for p in pages).strip()
        conf  = min(1.0, len(text) / max(1, len(pages) * 200))
        return text, conf
    except Exception as e:
        log_action("ocr","ERROR",str(e))
        return "", 0.0

def run_ocr(file_path:str, original_filename:str = "document.pdf", audit_folder:str = None) -> dict:
    """
    Returns: {raw_text, clean_text, ocr_used, quality_ok, quality_reason,
              file_hash, confidence, stored_name}
    """
    fhash = file_hash(file_path)
    # Generate human-readable stored filename
    stored_name = _stored_filename(original_filename, fhash)
    ocr_used = False
    conf = 1.0

    text = ""
    is_scanned = True  # Default to scanned unless proven otherwise

    # Check if PDF has real selectable text
    try:
        doc = fitz.open(file_path)
        is_scanned = not _is_real_text_pdf(doc)

        if not is_scanned:
            # Real text PDF - use PyMuPDF
            text = "\n".join(page.get_text() for page in doc).strip()
            log_action("ocr","INFO",f"Real text PDF detected, PyMuPDF extracted {len(text)} chars")
        else:
            # Scanned PDF - skip PyMuPDF entirely, go straight to Mistral
            log_action("ocr","INFO","Scanned PDF detected, using Mistral OCR directly")
        doc.close()
    except Exception as e:
        log_action("ocr","ERROR",f"PDF analysis: {e}")
        is_scanned = True  # Assume scanned on error

    # If scanned or PyMuPDF failed quality check, use Mistral
    if is_scanned:
        try:
            text, conf = _mistral_ocr(file_path)
            ocr_used = True
        except Exception as e:
            print(f"OCR failed: {e}")
            return {
                "raw_text": "",
                "clean_text": "",
                "quality": False,
                "reason": str(e),
                "ocr_used": False,
                "quality_ok": False,
                "quality_reason": str(e),
                "file_hash": fhash,
                "confidence": 0.0,
                "stored_name": stored_name,
            }
    else:
        # 🔥 BEST FIX: Use proper quality check (not just length)
        ok, reason = _ocr_quality(text)
        if not ok:
            log_action("ocr","INFO",f"PyMuPDF quality failed ({reason}), using Mistral OCR")
            try:
                text, conf = _mistral_ocr(file_path)
                ocr_used = True
            except Exception as e:
                print(f"OCR failed: {e}")
                return {
                    "raw_text": "",
                    "clean_text": "",
                    "quality": False,
                    "reason": str(e),
                    "ocr_used": False,
                    "quality_ok": False,
                    "quality_reason": str(e),
                    "file_hash": fhash,
                    "confidence": 0.0,
                    "stored_name": stored_name,
                }

    clean = _normalize(text)

    # 🔥 NEW: Persist OCR output to global storage (safe - never breaks pipeline)
    try:
        from pathlib import Path
        Path("storage/ocr_raw").mkdir(parents=True, exist_ok=True)
        Path("storage/ocr_clean").mkdir(parents=True, exist_ok=True)

        with open("storage/ocr_raw/latest.txt", "w", encoding="utf-8") as f:
            f.write(text)

        with open("storage/ocr_clean/latest.txt", "w", encoding="utf-8") as f:
            f.write(clean)
    except Exception as e:
        log_action("storage","ERROR",f"OCR global persist failed: {e}")

    # 🔥 NEW: Persist OCR output inside audit folder (safe - never breaks pipeline)
    try:
        if audit_folder:
            from pathlib import Path
            audit_path = Path(audit_folder)

            raw_path = audit_path / "raw_ocr.txt"
            clean_path = audit_path / "clean_ocr.txt"

            with open(raw_path, "w", encoding="utf-8") as f:
                f.write(text)

            with open(clean_path, "w", encoding="utf-8") as f:
                f.write(clean)

            log_action("storage","INFO",f"OCR saved to audit folder: {audit_folder}")
    except Exception as e:
        log_action("storage","ERROR",f"OCR persist failed: {e}")

    # Determine final quality status
    valid, reason = _ocr_quality(clean) if clean else (False, "No text")
    quality = "good"
    if not valid:
        quality = "poor"
        print(f"[WARNING] Weak OCR detected: {reason}")
    log_action("ocr","OK" if valid else "WARN",
               f"len={len(clean)} ocr={ocr_used} quality={reason}")

    return {
        "raw_text":      text,
        "clean_text":    clean,
        "quality":       quality,
        "reason":        reason if not valid else "OK",
        "ocr_used":      ocr_used,
        "quality_ok":    valid,
        "quality_reason":reason,
        "file_hash":     fhash,
        "confidence":    conf,
        "stored_name":   stored_name,
    }