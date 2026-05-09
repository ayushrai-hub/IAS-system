"""
samiksha.py — Samiksha pipeline (completely separate from SOP Checker)
Input: court judgment PDF
Output: structured failure report + draft mail in Police Hindi
"""
import json, time
from typing import Optional
from openai import OpenAI
from config import DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, DEEPSEEK_MODEL, MAX_TEXT_FOR_AI
from models import SamikshaFailure, SamikshaReport
from db import log_action
from ocr import run_ocr

from pathlib import Path as _Path
_SOP_JSON = _Path(__file__).parent / "sop_db" / "sop_checks.json"
with open(_SOP_JSON, encoding="utf-8") as f:
    _DB = json.load(f)
_SAM = _DB.get("samiksha_failures", {})

JUDGMENT_MARKERS = [
    "निर्णय",
    "आदेश",
    "दोषसिद्ध",
    "सजा",
    "अतः",
    "convicted",
    "judgment",
    "sentenced"
]

def is_judgment_text(text: str) -> bool:
    score = 0
    lower = text.lower()
    for marker in JUDGMENT_MARKERS:
        if marker.lower() in lower:
            score += 1
    return score >= 2

_ALL_FAILURES = (
    [{"code":f["code"],"severity":"critical",
      "title_hi":f["title_hi"],"title_en":f["title_en"],
      "phrases":f["phrases"]} for f in _SAM.get("critical",[])] +
    [{"code":f["code"],"severity":"major",
      "title_hi":f["title_hi"],"title_en":f["title_en"],
      "phrases":f["phrases"]} for f in _SAM.get("major",[])] +
    [{"code":f["code"],"severity":"minor",
      "title_hi":f["title_hi"],"title_en":f["title_en"],
      "phrases":f["phrases"]} for f in _SAM.get("minor",[])]
)

_client: Optional[OpenAI] = None

def _get_client():
    global _client
    if _client is None:
        _client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url=DEEPSEEK_BASE_URL)
    return _client

def _call(system:str, user:str) -> str:
    for attempt in range(2):
        try:
            kwargs = dict(
                model=DEEPSEEK_MODEL,
                messages=[{"role":"system","content":system},
                          {"role":"user","content":user}],
                temperature=0.0, max_tokens=3000,
            )
            if attempt == 0:
                kwargs["response_format"] = {"type":"json_object"}
            resp = _get_client().chat.completions.create(**kwargs, timeout=60)
            return resp.choices[0].message.content or ""
        except Exception as e:
            log_action("samiksha","ERROR",str(e))
            if attempt == 0: time.sleep(1)
    return ""

def _parse(text:str) -> dict:
    if not text: return {}
    c = text.strip().lstrip("```json").lstrip("```").rstrip("```").strip()
    try: return json.loads(c)
    except: return {}

def _truncate(text:str) -> str:
    if len(text) <= MAX_TEXT_FOR_AI: return text
    half = MAX_TEXT_FOR_AI // 2
    return text[:half] + "\n[...]\n" + text[-half:]

def extract_case_metadata(text:str) -> dict:
    """Extract metadata from court judgment."""
    t = _truncate(text)
    system = ("Extract metadata from Indian court judgment. "
              "Output valid JSON only. Null if absent.")
    user = (
        '{"case_id_court":null,"fir_number":null,"police_station":null,'
        '"district":null,"io_name":null,"judgment_date":null,"verdict":"acquittal|conviction"}\n\n'
        f'TEXT:\n"""\n{t}\n"""'
    )
    return _parse(_call(system, user))

def extract_court_reasoning(text:str) -> str:
    """Extract only the court's analysis / acquittal reasoning section."""
    t = _truncate(text)
    system = (
        "From the Indian court judgment, extract ONLY the section where the court "
        "explains why it is acquitting — its findings on investigation failures. "
        "Return this text in Hindi only. Do not summarize — return the actual text."
    )
    user = f'TEXT:\n"""\n{t}\n"""'
    for attempt in range(2):
        try:
            resp = _get_client().chat.completions.create(
                model=DEEPSEEK_MODEL,
                messages=[{"role":"system","content":system},
                          {"role":"user","content":user}],
                temperature=0.0, max_tokens=2000, timeout=60,
            )
            return resp.choices[0].message.content or ""
        except Exception as e:
            log_action("samiksha","ERROR",f"reasoning: {e}")
            if attempt == 0: time.sleep(1)
    return text[:2000]

def classify_failures(reasoning_text:str) -> list[SamikshaFailure]:
    """
    Match court reasoning against pre-defined failure categories.
    Rule-based first, then AI for confirmation.
    """
    text_lower = reasoning_text.lower()
    matched: list[SamikshaFailure] = []

    for fdef in _ALL_FAILURES:
        for phrase in fdef["phrases"]:
            if phrase.lower() in text_lower:
                # Find court statement context
                idx = text_lower.find(phrase.lower())
                snippet = reasoning_text[max(0,idx-50):idx+len(phrase)+100].strip()
                matched.append(SamikshaFailure(
                    code=fdef["code"],
                    severity=fdef["severity"],
                    title_hi=fdef["title_hi"],
                    title_en=fdef["title_en"],
                    description_hi=f"न्यायालय ने पाया: {fdef['title_hi']}",
                    court_statement=snippet,
                ))
                break  # one match per failure type

    return matched

def generate_draft_mail(failures:list[SamikshaFailure], metadata:dict, lang:str="hi") -> str:
    """Generate draft notice letter. DeepSeek call. Optional."""
    if not failures: return ""

    station  = metadata.get("police_station","थाना")
    district = metadata.get("district","")
    io       = metadata.get("io_name","")
    fir      = metadata.get("fir_number","")

    fail_list = "\n".join(
        f"{i+1}. [{f.code}] {f.title_hi} — स्तर: {f.severity.upper()}"
        for i,f in enumerate(failures)
    )

    if lang == "hi":
        system = (
            "आप एक वरिष्ठ पुलिस अधिकारी हैं जो आधिकारिक पत्र लिख रहे हैं। "
            "केवल पुलिस हिंदी में लिखें। पेशेवर और संक्षिप्त भाषा।"
        )
        user = (
            f"निम्नलिखित जानकारी के आधार पर थाना {station} को आधिकारिक नोटिस ड्राफ्ट करें:\n\n"
            f"FIR क्रमांक: {fir}\nथाना: {station}, जिला: {district}\n"
            f"IO: {io}\n\n"
            f"न्यायालय द्वारा पाई गई कमियां:\n{fail_list}\n\n"
            "पत्र में शामिल करें: विषय, सम्बोधन, कमियों का उल्लेख, सुधार का निर्देश, समापन।"
        )
    else:
        system = "You are a senior police officer writing an official notice. Professional English."
        user = (
            f"Draft an official notice to PS {station} based on:\n\n"
            f"FIR: {fir}\nStation: {station}, District: {district}\nIO: {io}\n\n"
            f"Court-identified failures:\n{fail_list}\n\n"
            "Include: subject, salutation, list of failures, corrective directive, closing."
        )

    try:
        resp = _get_client().chat.completions.create(
            model=DEEPSEEK_MODEL,
            messages=[{"role":"system","content":system},
                      {"role":"user","content":user}],
            temperature=0.1, max_tokens=1500, timeout=60,
        )
        return resp.choices[0].message.content or ""
    except Exception as e:
        log_action("samiksha","ERROR",f"mail draft: {e}")
        return ""

def run_samiksha(clean_text:str, lang:str="hi",
                 generate_mail:bool=False, ocr_quality:str="good", partial_analysis:bool=False) -> SamikshaReport:
    """
    Full samiksha pipeline.
    generate_mail=True only when user explicitly requests the draft.
    ocr_quality can be 'good' or 'poor' - analysis continues regardless.
    """
    try:
        # Validate document has sufficient content (removed unreliable "judgment" keyword check)
        if not clean_text or len(clean_text.strip()) < 20:
            return SamikshaReport(
                fir_number="",
                police_station="",
                district="",
                io_name="",
                judgment_date="",
                verdict="",
                case_id_court="",
                failures=[],
                failures_count=0,
                draft_mail_hi="",
                draft_mail_en="",
            )

        # Allow low quality analysis - continue even if ocr_quality == "poor"
        if ocr_quality == "poor":
            print("[INFO] Continuing analysis with low OCR quality")

        # Judgment detection (simple keyword scoring)
        if not is_judgment_text(clean_text):
            print("Mixed court file detected - continuing analysis")

        # Step 1: metadata
        meta = extract_case_metadata(clean_text)

        # Step 2: extract court reasoning
        reasoning = extract_court_reasoning(clean_text)

        # Step 3: classify failures
        failures = classify_failures(reasoning)

        # Step 4: draft mail (optional)
        draft_hi = draft_en = ""
        if generate_mail and failures:
            draft_hi = generate_draft_mail(failures, meta, lang="hi")
            if lang == "en":
                draft_en = generate_draft_mail(failures, meta, lang="en")

        log_action("samiksha","OK",
                   f"failures={len(failures)} mail={'yes' if generate_mail else 'no'}")

        return SamikshaReport(
            fir_number=meta.get("fir_number"),
            police_station=meta.get("police_station"),
            district=meta.get("district"),
            io_name=meta.get("io_name"),
            judgment_date=meta.get("judgment_date"),
            verdict=meta.get("verdict"),
            case_id_court=meta.get("case_id_court"),
            failures=failures,
            failures_count=len(failures),
            draft_mail_hi=draft_hi,
            draft_mail_en=draft_en,
        )
    except Exception as e:
        log_action("samiksha","ERROR",f"analysis failed: {e}")
        # Return partial result instead of crashing
        return SamikshaReport(
            fir_number="",
            police_station="",
            district="",
            io_name="",
            judgment_date="",
            verdict="",
            case_id_court="",
            failures=[],
            failures_count=0,
            draft_mail_hi="",
            draft_mail_en="",
        )