"""
samiksha.py — Samiksha pipeline (completely separate from SOP Checker)
Input: court judgment PDF
Output: structured failure report + draft mail in Police Hindi

Uses judgment_analyzer for AI-based reasoning extraction and failure classification.
"""
import json, time
from typing import Optional
from openai import OpenAI
from .config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL, MAX_TEXT_FOR_AI, SOP_JSON
from .models import SamikshaFailure, SamikshaReport
from .db import log_action

# Use the enhanced judgment analyzer module
from .judgment_analyzer import (
    extract_metadata,
    extract_court_reasoning,
    extract_failures_llm_from_judgment,
    _rule_based_matches,
    _ai_confirm_failures,
    _calculate_confidence,
    generate_draft_mail,
)
from .report_pdf import generate_samiksha_pdf

with open(SOP_JSON, encoding="utf-8") as f:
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
        _client = OpenAI(api_key=LLM_API_KEY, base_url=LLM_BASE_URL)
    return _client

def _call(system:str, user:str) -> str:
    for attempt in range(2):
        try:
            kwargs = dict(
                model=LLM_MODEL,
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

# ── NEW: Build SOP failure mapping ─────────────────────────────
def _build_sop_failure_mapping(failures: list[SamikshaFailure]) -> list[dict]:
    """Build detailed SOP mapping showing how court failures correlate to SOP checks."""
    mapping = []
    for f in failures:
        for sop_id in getattr(f, 'mapped_sop_ids', []):
            mapping.append({
                "failure_code": f.code,
                "failure_title_hi": f.title_hi,
                "mapped_sop_id": sop_id,
                "confidence": getattr(f, 'ai_confidence', 0.5),
                "ai_confirmed": getattr(f, 'ai_confirmed', False),
            })
    return mapping

def run_samiksha(clean_text:str, lang:str="hi",
                 generate_mail:bool=False, ocr_quality:str="good",
                 partial_analysis:bool=False,
                 ocr_quality_metrics:Optional[dict]=None) -> SamikshaReport:
    """
    Full samiksha pipeline using enhanced judgment_analyzer.
    """
    try:
        # Validate document has sufficient content
        if not clean_text or len(clean_text.strip()) < 20:
            return SamikshaReport(
                fir_number="", police_station="", district="",
                io_name="", judgment_date="", verdict="",
                case_id_court="", failures=[], failures_count=0,
                draft_mail_hi="", draft_mail_en="",
            )

        if ocr_quality == "poor":
            print("[INFO] Continuing analysis with low OCR quality")

        # Step 1: Extract metadata using AI (from judgment_analyzer)
        meta = extract_metadata(clean_text)

        # Step 2: Extract court reasoning using chain-of-thought
        reasoning = extract_court_reasoning(clean_text)

        # Step 3: Rule-based failure matching
        rule_matches = _rule_based_matches(reasoning)

        # Step 4: AI confirmation of failures
        failures = _ai_confirm_failures(reasoning, rule_matches, meta)

        # Step 4b: Generative extraction when catalogue phrases miss court wording
        if not failures:
            failures = extract_failures_llm_from_judgment(clean_text)

        # Step 5: Calculate confidence
        confidence = _calculate_confidence(failures, reasoning, ocr_quality)

        # Step 6: Build SOP failure mapping
        sop_mapping = _build_sop_failure_mapping(failures)

        # Step 7: Draft mail (optional)
        draft_hi = draft_en = ""
        if generate_mail and failures:
            draft_hi = generate_draft_mail(failures, meta, lang="hi")
            if lang == "en":
                draft_en = generate_draft_mail(failures, meta, lang="en")

        log_action("samiksha","OK",
                   f"failures={len(failures)} conf={confidence:.2f} mail={'yes' if generate_mail else 'no'}")

        report = SamikshaReport(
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
            ocr_quality_metrics=ocr_quality_metrics,
            confidence_score=confidence,
            sop_failure_mapping=sop_mapping,
        )

        # Generate PDF report as side effect
        try:
            pdf_path = generate_samiksha_pdf(report.model_dump(mode="json"))
            if pdf_path:
                log_action("samiksha", "INFO", f"PDF report generated: {pdf_path}")
        except Exception as e:
            log_action("samiksha", "WARN", f"PDF generation skipped: {e}")

        return report

    except Exception as e:
        log_action("samiksha","ERROR",f"analysis failed: {e}")
        import traceback; traceback.print_exc()
        return SamikshaReport(
            fir_number="", police_station="", district="",
            io_name="", judgment_date="", verdict="",
            case_id_court="", failures=[], failures_count=0,
            draft_mail_hi="", draft_mail_en="",
        )