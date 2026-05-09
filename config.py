import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR   = Path(__file__).parent
DB_PATH    = BASE_DIR / "ias.db"
UPLOAD_DIR = BASE_DIR / "storage" / "uploads"
SOP_JSON   = BASE_DIR / "sop_db" / "sop_checks.json"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

DEEPSEEK_API_KEY  = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1")
DEEPSEEK_MODEL    = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
MISTRAL_API_KEY   = os.getenv("MISTRAL_API_KEY", "")
MISTRAL_OCR_MODEL = "mistral-ocr-latest"

PYMUPDF_MIN_CHARS      = 200
HINDI_WORD_MIN_RATIO   = 0.15
OCR_CONFIDENCE_MIN     = 0.55
SECTION_CONFIDENCE_MIN = 0.60
KEYWORD_WINDOW         = 25
MAX_TEXT_FOR_AI        = 6000

PASS          = "PASS"
FAIL          = "FAIL"
CANNOT_VERIFY = "CANNOT_VERIFY"
INSUFFICIENT  = "INSUFFICIENT_DATA"

W_CRITICAL = 5
W_MAJOR    = 3
W_MINOR    = 1

PHASE_FIR         = "fir"
PHASE_CHARGESHEET = "chargesheet"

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
    missing = [k for k in ["DEEPSEEK_API_KEY","MISTRAL_API_KEY"] if not os.getenv(k)]
    if missing:
        print(f"[IAS] WARNING: Missing env keys: {missing}")
    else:
        print("[IAS] ✓ Config loaded")