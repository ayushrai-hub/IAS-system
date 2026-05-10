import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# Repository root (parent of the ``ias`` package): DB, storage/, sop_db/, frontend/, etc.
BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH    = BASE_DIR / "ias.db"
UPLOAD_DIR = BASE_DIR / "storage" / "uploads"
SOP_JSON   = BASE_DIR / "sop_db" / "sop_checks.json"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# NVIDIA NIM (OpenAI-compatible)
NVIDIA_API_KEY  = os.getenv("NVIDIA_API_KEY", "")
NVIDIA_BASE_URL = os.getenv("NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1")
NVIDIA_MODEL    = os.getenv("NVIDIA_MODEL", "meta/llama-3.1-70b-instruct")

# Primary LLM for judgment analysis (OpenAI-compatible). Prefer DeepSeek or any NIM endpoint.
# Example DeepSeek: DEEPSEEK_API_KEY=... DEEPSEEK_BASE_URL=https://api.deepseek.com DEEPSEEK_MODEL=deepseek-chat
LLM_API_KEY = (
    os.getenv("LLM_API_KEY")
    or os.getenv("DEEPSEEK_API_KEY")
    or NVIDIA_API_KEY
)
LLM_BASE_URL = (
    os.getenv("LLM_BASE_URL")
    or os.getenv("DEEPSEEK_BASE_URL")
    or NVIDIA_BASE_URL
)
LLM_MODEL = (
    os.getenv("LLM_MODEL")
    or os.getenv("DEEPSEEK_MODEL")
    or NVIDIA_MODEL
)

# Sarvam Document Intelligence OCR
SARVAM_API_SUBSCRIPTION_KEY = os.getenv("SARVAM_API_SUBSCRIPTION_KEY", "")

# ── OCR / TEXT PARAMS ───────────────────────────────────────────
PYMUPDF_MIN_CHARS      = 200
HINDI_WORD_MIN_RATIO   = 0.15
OCR_CONFIDENCE_MIN     = 0.55
SECTION_CONFIDENCE_MIN = 0.60
KEYWORD_WINDOW         = 25
MAX_TEXT_FOR_AI        = 6000

# ── IMAGE PREPROCESSING PARAMS ─────────────────────────────────
ENABLE_PREPROCESSING     = True
PREPROCESS_DPI_TARGET    = 300
PREPROCESS_CONTRAST      = 1.5
PREPROCESS_BINARIZE      = True
PREPROCESS_DENOISE       = True
PREPROCESS_DESKEW        = True
PREPROCESS_MAX_PAGES     = 50

# ── OCR QUALITY THRESHOLDS ────────────────────────────────────
OCR_QUALITY_GOOD_THRESHOLD    = 0.80
OCR_QUALITY_MODERATE_THRESHOLD = 0.55
OCR_QUALITY_POOR_THRESHOLD    = 0.30
OCR_QUALITY_MIN_CHARS         = 50
OCR_HINDI_MIN_RATIO           = 0.10
OCR_GARBAGE_CRITICAL          = 0.40

# ── CHUNKING PARAMS ────────────────────────────────────────────
CHUNK_SIZE               = 4000
CHUNK_OVERLAP            = 500
CHUNK_MIN_SIZE           = 200

# ── JUDGMENT ANALYZER PARAMS ──────────────────────────────────
FAILURE_AI_CONFIRM_MIN_CONF = 0.60   # min AI confidence to confirm failure
SOP_MAPPING_MIN_CONF        = 0.50   # min confidence for SOP mapping
JUDGMENT_REASONING_MIN_WORDS = 50    # min words for usable reasoning
MAX_CHUNKS_AI               = 3      # max chunks to send for detailed analysis

# ── CONFIDENCE & WEIGHTS ───────────────────────────────────────
CONFIDENCE_AI_PENALTY    = 2
CONFIDENCE_AI_MAX_PEN    = 20
CONFIDENCE_WEAK_PENALTY  = 3
CONFIDENCE_WEAK_MAX_PEN  = 15
CONFIDENCE_OCR_PENALTY   = 10
CONFIDENCE_PARTIAL_PEN   = 15
CONFIDENCE_HANDWRITTEN   = 20

PASS          = "PASS"
FAIL          = "FAIL"
CANNOT_VERIFY = "CANNOT_VERIFY"
INSUFFICIENT  = "INSUFFICIENT_DATA"

W_CRITICAL = 5
W_MAJOR    = 3
W_MINOR    = 1

PHASE_FIR         = "fir"
PHASE_CHARGESHEET = "chargesheet"

# ── Official letter PDF (supervisory / warning-style memo) ─────────
IAS_ORGANIZATION_LABEL = os.getenv(
    "IAS_ORGANIZATION_LABEL",
    "मध्यप्रदेश पुलिस — Intelligent Audit System (IAS)",
)
IAS_SIGNING_OFFICER_NAME = os.getenv("IAS_SIGNING_OFFICER_NAME", "")
IAS_SIGNING_OFFICER_DESIGNATION = os.getenv(
    "IAS_SIGNING_OFFICER_DESIGNATION",
    "वरिष्ठ पर्यवेक्षक अधिकारी",
)
# Server-local image path (PNG/JPG) embedded above signature line — not a cryptographic DSC.
IAS_DIGITAL_SIGNATURE_PATH = os.getenv("IAS_DIGITAL_SIGNATURE_PATH", "").strip()

# ── API auth (Phase 3) — default off for local dev ─────────────────
IAS_REQUIRE_AUTH = os.getenv("IAS_REQUIRE_AUTH", "").lower() in ("1", "true", "yes")
IAS_AUTH_PROTECT_READS = os.getenv("IAS_AUTH_PROTECT_READS", "").lower() in ("1", "true", "yes")
IAS_API_TOKEN = os.getenv("IAS_API_TOKEN", "").strip()
IAS_ADMIN_TOKEN = os.getenv("IAS_ADMIN_TOKEN", "").strip()
_api_role_raw = os.getenv("IAS_API_TOKEN_ROLE", "supervisor").strip().lower()
IAS_API_TOKEN_ROLE_PARSED: str = "viewer" if _api_role_raw == "viewer" else "supervisor"
IAS_JWT_SECRET = os.getenv("IAS_JWT_SECRET", "").strip()
_jwt_aud = os.getenv("IAS_JWT_AUDIENCE", "").strip()
IAS_JWT_AUDIENCE: str | None = _jwt_aud if _jwt_aud else None

# ── Official letter PDF engine (Phase 5): auto | html | fpdf ──────────────
IAS_LETTER_PDF_ENGINE = os.getenv("IAS_LETTER_PDF_ENGINE", "auto").strip().lower()

# ── Rate limit (Phase 4) — POST /api/* per client IP, process-local ───────
try:
    IAS_RATE_LIMIT_POST_PER_MINUTE = max(0, int(os.getenv("IAS_RATE_LIMIT_POST_PER_MINUTE", "0")))
except ValueError:
    IAS_RATE_LIMIT_POST_PER_MINUTE = 0

SECTION_TYPES = ["fir","arrest","seizure","witness","evidence","scene","medical","general"]

SECTION_CRIME_MAP = {
    "302":"murder","103":"murder","304":"murder","105":"murder",
    "376":"rape","64":"rape","354":"rape",
    "pocso":"pocso","POCSO":"pocso",
    "363":"kidnapping","137":"kidnapping","364":"kidnapping","365":"kidnapping",
    "392":"robbery","309":"robbery",
    "395":"dacoity","310":"dacoity",
    "66":"cyber","66c":"cyber","66d":"cyber","66f":"cyber",
    "67":"cyber","67a":"cyber","67b":"cyber",
}

CRIME_GROUP_MAP = {
    "murder":           ["A","B","C","D","E"],
    "rape":             ["A","C","D","E","F"],
    "pocso":            ["A","C","D","E","F","H"],
    "kidnapping":       ["A","B","C","D","E"],
    "kidnapping_minor": ["A","C","D","E","F","H"],
    "cyber":            ["A","C","D","G"],
    "missing_child":    ["A","H"],
    "robbery":          ["A","B","C","D","E"],
    "dacoity":          ["A","B","C","D","E"],
    "unknown":          ["A"],
}

def validate_config():
    missing_sarvam = not os.getenv("SARVAM_API_SUBSCRIPTION_KEY")
    missing_llm = not (
        os.getenv("LLM_API_KEY")
        or os.getenv("DEEPSEEK_API_KEY")
        or os.getenv("NVIDIA_API_KEY")
    )
    if missing_sarvam:
        print("[IAS] WARNING: SARVAM_API_SUBSCRIPTION_KEY missing — OCR for scanned PDFs will fail.")
    if missing_llm:
        print("[IAS] WARNING: No LLM API key (LLM_API_KEY / DEEPSEEK_API_KEY / NVIDIA_API_KEY) — judgment analysis will fail.")
    if not missing_sarvam and not missing_llm:
        print("[IAS] ✓ Config loaded")
    if IAS_REQUIRE_AUTH:
        if not (IAS_API_TOKEN or IAS_ADMIN_TOKEN or IAS_JWT_SECRET):
            print(
                "[IAS] WARNING: IAS_REQUIRE_AUTH is set but no IAS_API_TOKEN / "
                "IAS_ADMIN_TOKEN / IAS_JWT_SECRET — authenticated API calls will 401."
            )
        else:
            print("[IAS] API auth enabled (mutations require Bearer token).")
    if IAS_RATE_LIMIT_POST_PER_MINUTE > 0:
        print(f"[IAS] POST rate limit: {IAS_RATE_LIMIT_POST_PER_MINUTE}/min per IP (process-local).")