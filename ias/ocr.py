"""
ocr.py — Node 1
Enhanced OCR pipeline with:
1. Image preprocessing for scanned PDFs (deskew, binarize, contrast)
2. PyMuPDF first, Sarvam fallback via sarvamai SDK
3. Comprehensive OCR quality scoring
4. Expanded Devanagari correction map
5. Graceful degradation for poor/critical OCR
"""
import hashlib, re, logging
import fitz
import zipfile
from uuid import uuid4
from pathlib import Path
from datetime import datetime
from typing import Optional

from .config import (
    SARVAM_API_SUBSCRIPTION_KEY,
    PYMUPDF_MIN_CHARS,
    HINDI_WORD_MIN_RATIO,
    MAX_TEXT_FOR_AI,
    ENABLE_PREPROCESSING,
    PREPROCESS_DPI_TARGET,
    PREPROCESS_CONTRAST,
    PREPROCESS_BINARIZE,
    PREPROCESS_DENOISE,
    PREPROCESS_DESKEW,
    PREPROCESS_MAX_PAGES,
    OCR_QUALITY_GOOD_THRESHOLD,
    OCR_QUALITY_MODERATE_THRESHOLD,
    OCR_QUALITY_POOR_THRESHOLD,
)
from .db import log_action
from .models import OCRQualityMetrics
from .preprocess import preprocess_and_get_pdf_bytes
from .chunker import chunk_text

# sarvamai is installed in venv
try:
    from sarvamai import SarvamAI
    _HAS_SARVAM = True
except ImportError:
    SarvamAI = None
    _HAS_SARVAM = False

logger = logging.getLogger(__name__)

# Ensure storage directories exist
STORAGE_DIRS = {
    "uploads":    Path("storage/uploads"),
    "ocr_raw":    Path("storage/ocr_raw"),
    "ocr_clean":  Path("storage/ocr_clean"),
    "sop_matches":Path("storage/sop_matches"),
    "ai_analysis":Path("storage/ai_analysis"),
    "reports":    Path("storage/reports"),
}
for dir_path in STORAGE_DIRS.values():
    dir_path.mkdir(parents=True, exist_ok=True)


# ── Utility functions ────────────────────────────────────

def _secure_filename(filename: str) -> str:
    if not filename:
        return "document.pdf"
    safe = re.sub(r'[^\w\-\.]', '_', filename)
    safe = re.sub(r'_+', '_', safe)
    return safe[:100] if len(safe) > 100 else safe


def _stored_filename(original_name: str, fhash: str) -> str:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_name = _secure_filename(original_name)
    base_name = Path(safe_name).stem
    ext = Path(safe_name).suffix or ".pdf"
    return f"{timestamp}_{base_name}_{fhash[:8]}{ext}"


def file_hash(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


# ── Expanded OCR Correction Map (50+ patterns) ───────────

OCR_CORRECTIONS = [
    # Matra errors (common in Devanagari OCR)
    ("f", "ि"),         # short i matra
    ("Q", "ी"),         # long i matra
    ("q", "ु"),         # u matra
    ("R", "ू"),         # long u matra
    ("L", "ृ"),         # ri matra
    ("M", "े"),         # e matra
    ("N", "ै"),         # ai matra
    ("Hl", "ो"),        # o matra
    ("H", "ः"),         # visarga
    ("Z", "ॉ"),         # candra o
    ("z", "ऑ"),         # candra o alternative
    ("J", "ं"),         # anusvara
    ("K", "ँ"),         # chandrabindu
    ("P", "।"),         # danda (full stop)
    ("p", "॥"),         # double danda

    # Common OCR confusion pairs
    ("स ल", "सील"),
    ("गवह", "गवाह"),
    ("जब त", "जब्त"),
    ("सलबद", "सीलबंद"),
    ("पचनामा", "पंचनामा"),
    ("गरफतार", "गिरफ्तार"),
    ("मजसटरट", "मजिस्ट्रेट"),
    ("थान", "थाना"),
    ("पर वक", "परिवक"),
    ("अभयोग", "अभियोग"),
    ("अभयुक", "अभियुक्त"),
    ("अपरध", "अपराध"),
    ("अनसन", "अनुसं"),
    ("अनस ध न", "अनुसंधान"),
    ("आरप", "आरोप"),
    ("इसम", "इसमें"),
    ("उपन रक", "उपनिरीक्षक"),
    ("कथन", "कथन"),
    ("घटनासथल", "घटनास्थल"),
    ("चलन", "चालान"),
    ("जब", "जब्त"),
    ("जपत", "जप्त"),
    ("जबत", "जब्त"),
    ("जॉच", "जांच"),
    ("जॉचकत", "जांचकर्ता"),
    ("धर", "धारा"),
    ("नयाय", "न्याय"),
    ("नयायलय", "न्यायालय"),
    ("पर षण", "परीक्षण"),
    ("परशन", "परीक्षण"),
    ("परत", "प्रति"),
    ("परमण", "प्रमाण"),
    ("प्रदर श", "प्रदर्श"),
    ("फ र स क", "फॉरेंसिक"),
    ("बर मद", "बरामद"),
    ("बर म", "बरामद"),
    ("म क पर", "मौके पर"),
    ("मज स ट र ट", "मजिस्ट्रेट"),
    ("म ल", "मौका"),
    ("ल खत", "लिखित"),
    ("शह द", "शहीद"),
    ("स कष", "साक्षी"),
    ("स कष य", "साक्ष्य"),
    ("स ब त", "सबूत"),
    ("स मन", "सामने"),
    ("स लब द", "सीलबंद"),
    ("स पण", "संपूर्ण"),
    ("स ल", "सील"),
    ("हसत खर", "हस्ताक्षर"),
    ("हज र", "हाजिर"),
    ("अभ ल ख", "अभिलेख"),
    ("अभ य क", "अभियुक्त"),
    ("चकष दर श", "चक्षुदर्शी"),
    ("द खर ख", "देखरेख"),
    ("नजर नक श", "नजरी नक्शा"),
    ("नजर नकश", "नजरी नक्शा"),
    ("पडत ल", "पड़ताल"),
    ("पर दर श", "प्रदर्श"),
    ("पर व क षण", "पर्यवेक्षण"),
    ("पर व क षक", "पर्यवेक्षक"),
    ("फ ट", "फोटो"),
    ("ब य न", "बयान"),
    ("भ म क", "भूमिका"),
    ("म लख न", "मालखाना"),
    ("र जन मच", "रोजनामचा"),
    ("श लब द", "शीलबंद"),
    ("श न ख त", "शिनाख्ती"),
    ("स कष ण", "साक्षीकरण"),
    ("स ब द", "सीलबंद"),
    ("स लब द", "सीलबंद"),
    ("हसत क षर", "हस्ताक्षर"),

    # English/Hindi mixed corrections
    ("Sec ", "धारा "),
    ("U/S ", "धारा "),
    ("FIR No.", "FIR क्रमांक"),
    ("PS ", "थाना "),
    ("IO ", "विवेचक "),
]

# Garbage patterns indicating corrupted/scanned PDF text
GARBAGE_PATTERNS = [
    "qRI", "q-{", "fr.", "w.w", "s-d", "€",
    "-", "fj", "fk", "fl", "fm", "fn", "fo",
    "xcg", "vbn", "asd", "qwe", "zxc",
    "\\\\", "\\\"", "\\n\\n\\n", "ÿ", "þ",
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


# ── OCR Quality Assessment ───────────────────────────────

def _hindi_ratio(text: str) -> float:
    chars = [c for c in text if c.strip()]
    if not chars:
        return 0.0
    hindi = sum(1 for c in chars if '\u0900' <= c <= '\u097F')
    return hindi / len(chars)


def _garbage_score(text: str) -> float:
    """Detect corrupted OCR output from scanned PDFs."""
    count = sum(text.count(p) for p in GARBAGE_PATTERNS)
    return count / max(len(text.split()), 1) if text.split() else 0.0


def _non_alpha_ratio(text: str) -> float:
    """Ratio of non-alphanumeric characters (excluding whitespace)."""
    if not text:
        return 0.0
    non_alpha = sum(1 for c in text if not c.isalnum() and not c.isspace())
    return non_alpha / len(text)


def _whitespace_ratio(text: str) -> float:
    """Ratio of whitespace characters."""
    if not text:
        return 0.0
    spaces = sum(1 for c in text if c.isspace())
    return spaces / len(text)


def assess_ocr_quality(text: str) -> OCRQualityMetrics:
    """
    Multi-dimensional OCR quality assessment.
    Returns comprehensive OCRQualityMetrics with tier classification.
    """
    metrics = OCRQualityMetrics(
        char_count=len(text),
        reasons=[],
    )

    if not text or len(text.strip()) < 20:
        metrics.overall_score = 0.0
        metrics.tier = "critical"
        metrics.reasons.append("No text extracted")
        return metrics

    # Dimension 1: Hindi character ratio
    hindi_r = _hindi_ratio(text)
    metrics.hindi_char_ratio = hindi_r
    if hindi_r < 0.05:
        metrics.reasons.append(f"Very low Hindi content: {hindi_r:.2f}")

    # Dimension 2: Garbage pattern density
    garbage = _garbage_score(text)
    metrics.garbage_pattern_density = garbage
    if garbage > 0.3:
        metrics.reasons.append(f"High garbage density: {garbage:.2f}")

    # Dimension 3: Non-alpha ratio
    non_alpha = _non_alpha_ratio(text)
    metrics.non_alpha_ratio = non_alpha
    if non_alpha > 0.3:
        metrics.reasons.append(f"High non-alphanumeric: {non_alpha:.2f}")

    # Dimension 4: Whitespace ratio (corrupted OCR tends to have abnormal ratios)
    ws = _whitespace_ratio(text)
    metrics.whitespace_ratio = ws
    if ws < 0.05 or ws > 0.5:
        metrics.reasons.append(f"Abnormal whitespace ratio: {ws:.2f}")

    # Dimension 5: Word recognition estimate
    words = text.split()
    if words:
        recognized = sum(1 for w in words if len(w) > 1 and
                        any(c.isalpha() for c in w))
        metrics.word_recognition_rate = recognized / len(words)

    # Compute overall score (0.0 to 1.0)
    penalty = 0.0

    if hindi_r < 0.15:
        penalty += 0.15 * (1 - hindi_r / 0.15)

    penalty += min(0.4, garbage * 1.5)

    if non_alpha > 0.15:
        penalty += min(0.3, (non_alpha - 0.15) * 2)

    if ws < 0.05:
        penalty += 0.2
    elif ws > 0.4:
        penalty += min(0.2, (ws - 0.4) * 2)

    metrics.overall_score = max(0.0, round(1.0 - penalty, 3))

    # Determine tier
    if metrics.overall_score >= 0.65:
        metrics.tier = "good"
    elif metrics.overall_score >= 0.45:
        metrics.tier = "moderate"
    elif metrics.overall_score >= 0.20:
        metrics.tier = "poor"
    else:
        metrics.tier = "critical"

    metrics.reasons.append(f"Score: {metrics.overall_score:.2f} ({metrics.tier})")
    return metrics


def _is_real_text_pdf(doc: fitz.Document) -> bool:
    """Check if PDF has real selectable text (not scanned images)."""
    text_chars = 0
    for page in doc:
        text = page.get_text().strip()
        text_chars += len(text)
        image_list = page.get_images()
        if image_list and len(text) < 50:
            return False
    return text_chars > 500


def get_document_type_estimate(doc: fitz.Document) -> dict:
    """
    Estimate document characteristics: scanned vs digital,
    page count, image count, estimated DPI.
    """
    total_text = 0
    total_images = 0
    pdf_pages = len(doc)

    for page in doc:
        text = page.get_text().strip()
        total_text += len(text)
        total_images += len(page.get_images())

    is_scanned = total_images > pdf_pages * 0.5 or total_text < 200

    return {
        "page_count": pdf_pages,
        "total_text_chars": total_text,
        "total_images": total_images,
        "is_scanned": is_scanned,
    }


def _pymupdf_aggregate_text(path: str) -> str:
    """
    Extract all page text via PyMuPDF. Used when Sarvam is unavailable, fails,
    or returns empty — many PDFs still have a usable (partial) text layer.
    """
    try:
        doc = fitz.open(path)
        parts: list[str] = []
        for page in doc:
            t = (page.get_text() or "").strip()
            if len(t) < 8:
                td = page.get_text("dict") or {}
                lines_out: list[str] = []
                for block in td.get("blocks") or []:
                    if block.get("type") != 0:
                        continue
                    for line in block.get("lines") or []:
                        seg = "".join(
                            (s.get("text") or "") for s in (line.get("spans") or [])
                        )
                        if seg.strip():
                            lines_out.append(seg.strip())
                t = "\n".join(lines_out)
            if t:
                parts.append(t)
        doc.close()
        return "\n\n".join(parts).strip()
    except Exception as e:
        log_action("ocr", "WARN", f"PyMuPDF aggregate text failed: {e}")
        return ""


def _normalize(text: str) -> str:
    """Comprehensive text normalization with expanded corrections."""
    text = text.replace("\f", "\n").replace("\r", "\n")
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]+", " ", text)

    text = re.sub(
        r"\b(?:u/s|U/S|Section|Sec\.?|धारा|अन्तर्गत धारा)\s*",
        "Sec ", text, flags=re.IGNORECASE
    )

    for wrong, right in OCR_CORRECTIONS:
        text = text.replace(wrong, right)

    lines = [line.strip() for line in text.split("\n")]
    return "\n".join(lines).strip()


# ── Sarvam OCR Call ──────────────────────────────────────

_SARVAM_TEXT_EXTENSIONS = {".md", ".txt", ".markdown", ".json", ".html", ".htm"}


def _collect_sarvam_extracted_text(extracted_root: Path) -> str:
    """Gather decoded text from Sarvam zip output (not only *.md)."""
    parts: list[str] = []
    if not extracted_root.exists():
        return ""
    for p in sorted(extracted_root.rglob("*")):
        if not p.is_file():
            continue
        if "__MACOSX" in p.parts:
            continue
        if p.suffix.lower() not in _SARVAM_TEXT_EXTENSIONS:
            continue
        try:
            raw = p.read_bytes()
        except OSError:
            continue
        if not raw.strip():
            continue
        if b"\x00" in raw[: min(len(raw), 12000)]:
            continue
        parts.append(raw.decode("utf-8", errors="ignore"))
    return "\n\n".join(parts).strip()


def _sarvam_ocr_single_attempt(
    path: str,
    language: str,
    enable_preprocess: bool,
) -> tuple[str, float]:
    """One Sarvam Document Intelligence job. Returns (text, confidence_heuristic)."""
    ocr_path = path
    temp_preproc = None
    try:
        if enable_preprocess and ENABLE_PREPROCESSING:
            pdf_bytes = preprocess_and_get_pdf_bytes(
                path,
                dpi=PREPROCESS_DPI_TARGET,
                contrast=PREPROCESS_CONTRAST,
                binarize=PREPROCESS_BINARIZE,
                denoise=PREPROCESS_DENOISE,
                deskew=PREPROCESS_DESKEW,
                max_pages=PREPROCESS_MAX_PAGES,
            )
            temp_preproc = f"/tmp/ias_preproc_{uuid4().hex}.pdf"
            with open(temp_preproc, "wb") as f:
                f.write(pdf_bytes)
            ocr_path = temp_preproc
            log_action(
                "ocr",
                "INFO",
                f"Sarvam preprocessed PDF: {len(pdf_bytes)} bytes lang={language}",
            )
        else:
            log_action("ocr", "INFO", f"Sarvam raw PDF path lang={language}")

        client = SarvamAI(api_subscription_key=SARVAM_API_SUBSCRIPTION_KEY)
        job = client.document_intelligence.create_job(
            language=language, output_format="md"
        )
        job.upload_file(ocr_path)
        job.start()
        status = job.wait_until_complete(timeout=1200.0)
        state = getattr(status, "job_state", "") or getattr(status, "state", "")
        log_action("ocr", "INFO", f"Sarvam job_state={state} lang={language}")

        out_dir = Path("storage") / "ocr_raw" / f"sarvam_{uuid4().hex}"
        out_dir.mkdir(parents=True, exist_ok=True)
        zip_path = out_dir / "output.zip"
        job.download_output(str(zip_path))

        extracted = out_dir / "extracted"
        extracted.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(extracted)

        text = _collect_sarvam_extracted_text(extracted)

        quality = assess_ocr_quality(text)
        return text, quality.overall_score
    finally:
        if temp_preproc:
            try:
                Path(temp_preproc).unlink(missing_ok=True)
            except Exception:
                pass


def _sarvam_ocr(path: str) -> tuple[str, float]:
    """
    Sarvam OCR with fallbacks: Hindi vs English locale; preprocess on/off.
    Picks the longest usable transcript when outputs disagree.
    """
    if not SARVAM_API_SUBSCRIPTION_KEY or not _HAS_SARVAM:
        log_action("ocr", "WARN", "Sarvam unavailable (key or SDK missing)")
        return "", 0.0

    variants = [
        ("hi-IN", True),
        ("hi-IN", False),
        ("en-IN", True),
    ]
    best_text, best_conf = "", 0.0

    for lang, preproc in variants:
        try:
            t, c = _sarvam_ocr_single_attempt(path, lang, preproc)
            if len(t.strip()) > len(best_text.strip()):
                best_text, best_conf = t, c
            qt = assess_ocr_quality(t)
            if len(t.strip()) >= PYMUPDF_MIN_CHARS and qt.tier in ("good", "moderate"):
                log_action("ocr", "INFO", f"Sarvam OK early exit lang={lang} preproc={preproc}")
                return t, c
        except Exception as e:
            log_action("ocr", "WARN", f"Sarvam attempt lang={lang} preproc={preproc}: {e}")
            continue

    if not best_text.strip():
        log_action("ocr", "ERROR", "Sarvam OCR: all attempts produced empty text")
    return best_text, best_conf


# ── Main OCR Pipeline ────────────────────────────────────

def run_ocr(file_path: str, original_filename: str = "document.pdf",
            audit_folder: str = None) -> dict:
    """
    Enhanced OCR pipeline with preprocessing, quality scoring, and persistence.

    Pipeline:
    1. Check if PDF has real text (PyMuPDF)
    2. If text PDF, extract with PyMuPDF
    3. If scanned, preprocess and run Sarvam OCR
    4. Quality assessment with tier classification
    5. Normalize and correct OCR output
    6. Persist to audit folder and global storage

    Returns dict with comprehensive OCR results.
    """
    fhash = file_hash(file_path)
    stored_name = _stored_filename(original_filename, fhash)
    ocr_used = False
    conf = 1.0

    text = ""
    is_scanned = True
    doc_info = {}

    # Step 1: Analyze PDF characteristics
    try:
        doc = fitz.open(file_path)
        doc_info = get_document_type_estimate(doc)
        is_scanned = doc_info.get("is_scanned", True)

        if not is_scanned:
            text = "\n".join(page.get_text() for page in doc).strip()
            log_action("ocr", "INFO",
                       f"Real text PDF: {len(text)} chars from {len(doc)} pages")
        else:
            log_action("ocr", "INFO",
                       f"Scanned PDF: {doc_info.get('page_count', '?')} pages, "
                       f"{doc_info.get('total_images', '?')} images")
        doc.close()
    except Exception as e:
        log_action("ocr", "ERROR", f"PDF analysis: {e}")
        is_scanned = True

    # Step 2: Extract text (Sarvam for scanned, PyMuPDF for text)
    if is_scanned:
        try:
            text, conf = _sarvam_ocr(file_path)
            ocr_used = True
        except Exception as e:
            logger.exception("Sarvam OCR failed")
            return {
                "raw_text": "",
                "clean_text": "",
                "quality": "critical",
                "reason": f"Sarvam OCR error: {e}",
                "ocr_used": False,
                "quality_ok": False,
                "quality_reason": str(e),
                "quality_metrics": assess_ocr_quality("").model_dump(),
                "file_hash": fhash,
                "confidence": 0.0,
                "stored_name": stored_name,
                "document_info": doc_info,
            }
    else:
        quality = assess_ocr_quality(text)
        if quality.tier in ("poor", "critical"):
            log_action("ocr", "INFO",
                       f"PyMuPDF quality {quality.tier}, trying Sarvam")
            try:
                sarvam_text, sarvam_conf = _sarvam_ocr(file_path)
                sarvam_quality = assess_ocr_quality(sarvam_text)
                if sarvam_quality.overall_score > quality.overall_score:
                    text = sarvam_text
                    conf = sarvam_conf
                    ocr_used = True
                    log_action("ocr", "INFO", "Sarvam OCR replaced PyMuPDF (better quality)")
            except Exception:
                pass

    # Step 2b: Text-layer PDFs often have little/no usable Unicode — force Sarvam
    probe_clean = _normalize(text)
    pq = assess_ocr_quality(probe_clean)
    weak_native = len(probe_clean.strip()) < PYMUPDF_MIN_CHARS or pq.tier in (
        "poor",
        "critical",
    )
    if (
        weak_native
        and not ocr_used
        and SARVAM_API_SUBSCRIPTION_KEY
        and _HAS_SARVAM
    ):
        log_action("ocr", "INFO", "Weak native PDF text — running Sarvam OCR")
        try:
            alt, alt_conf = _sarvam_ocr(file_path)
            alt_clean = _normalize(alt)
            if len(alt_clean.strip()) > len(probe_clean.strip()):
                text, conf = alt, alt_conf
                ocr_used = True
                log_action("ocr", "INFO", "Sarvam replaced weak native extraction")
        except Exception as e:
            log_action("ocr", "WARN", f"Sarvam fallback after native PDF: {e}")

    # Step 2c: If transcript is still nearly empty, merge longest of Sarvam vs PyMuPDF
    # (scanned PDFs with no API key, Sarvam outage, or useless cloud output).
    native_agg = _pymupdf_aggregate_text(file_path)
    if len(native_agg.strip()) > len(text.strip()):
        text = native_agg
        ocr_used = False
        log_action(
            "ocr",
            "INFO",
            f"Using PyMuPDF text layer ({len(native_agg)} chars); cloud OCR transcript shorter or empty",
        )

    # Step 3: Normalize and clean
    clean = _normalize(text)

    # Step 4: Quality assessment of final output
    quality_metrics = assess_ocr_quality(clean)
    valid = quality_metrics.tier not in ("critical",)
    quality = quality_metrics.tier

    # Step 5: Chunk document using chunker module
    chunks = []
    if clean:
        chunk_objs = chunk_text(clean)
        chunks = [c["text"] for c in chunk_objs]

    # Step 6: Persist to storage
    try:
        Path("storage/ocr_raw").mkdir(parents=True, exist_ok=True)
        Path("storage/ocr_clean").mkdir(parents=True, exist_ok=True)
        with open("storage/ocr_raw/latest.txt", "w", encoding="utf-8") as f:
            f.write(text)
        with open("storage/ocr_clean/latest.txt", "w", encoding="utf-8") as f:
            f.write(clean)
    except Exception as e:
        log_action("storage", "ERROR", f"OCR global persist failed: {e}")

    # Step 7: Persist to audit folder
    try:
        if audit_folder:
            audit_path = Path(audit_folder)
            (audit_path / "raw_ocr.txt").write_text(text, encoding="utf-8")
            (audit_path / "clean_ocr.txt").write_text(clean, encoding="utf-8")
            log_action("storage", "INFO", f"OCR saved to audit: {audit_folder}")
    except Exception as e:
        log_action("storage", "ERROR", f"OCR audit persist failed: {e}")

    log_action("ocr", "OK" if valid else "WARN",
               f"len={len(clean)} tier={quality} ocr={ocr_used}")

    return {
        "raw_text":           text,
        "clean_text":         clean,
        "quality":            quality,
        "quality_ok":         valid,
        "quality_reason":     "; ".join(quality_metrics.reasons),
        "quality_metrics":    quality_metrics.model_dump(),
        "ocr_used":           ocr_used,
        "file_hash":          fhash,
        "confidence":         conf,
        "stored_name":        stored_name,
        "is_scanned":         is_scanned,
        "document_info":      doc_info,
        "chunks":             chunks,
    }