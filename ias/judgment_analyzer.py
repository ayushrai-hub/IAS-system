"""
judgment_analyzer.py — Enhanced judgment analysis module.

Purpose: Structured extraction of court reasoning, AI-confirmed failure
classification, SOP mapping between court failures and SOP check IDs.

Pipeline:
1. Metadata extraction (AI with chunking)
2. Court reasoning extraction with chain-of-thought (AI with chunking)
3. Failure classification (rule-based + AI confirmation)
4. Confidence scoring per detection
5. Draft mail generation
"""
import json
import re
import time
from typing import Optional

from openai import OpenAI
from .config import (
    LLM_API_KEY,
    LLM_BASE_URL,
    LLM_MODEL,
    MAX_TEXT_FOR_AI,
    FAILURE_AI_CONFIRM_MIN_CONF,
    JUDGMENT_REASONING_MIN_WORDS,
    MAX_CHUNKS_AI,
    SOP_JSON,
)
from .models import SamikshaFailure, Severity
from .db import log_action
from .chunker import chunk_text, is_long_document

# Load SOP checks for mapping
with open(SOP_JSON, encoding="utf-8") as f:
    _DB = json.load(f)
_SAM = _DB.get("samiksha_failures", {})

_ALL_FAILURES = (
    [{"code": f["code"], "severity": "critical",
      "title_hi": f["title_hi"], "title_en": f["title_en"],
      "phrases": f["phrases"]} for f in _SAM.get("critical", [])] +
    [{"code": f["code"], "severity": "major",
      "title_hi": f["title_hi"], "title_en": f["title_en"],
      "phrases": f["phrases"]} for f in _SAM.get("major", [])] +
    [{"code": f["code"], "severity": "minor",
      "title_hi": f["title_hi"], "title_en": f["title_en"],
      "phrases": f["phrases"]} for f in _SAM.get("minor", [])]
)

# SOP-to-failure mapping: maps samiksha failure codes to SOP check IDs
SOP_FAILURE_MAPPING = {
    "S-C1": ["SCN-05", "ARR-08"],
    "S-C2": ["SCN-04", "ARR-04", "ARR-10"],
    "S-C3": ["WIT-01"],
    "S-C4": ["WIT-04", "WIT-05"],
    "S-C5": ["EVD-01", "EVD-12"],
    "S-M1": ["WIT-01"],
    "S-M2": ["WIT-04", "WIT-05"],
    "S-M3": ["EVD-01"],
    "S-M4": ["UNI-06"],
    "S-M5": ["WIT-01"],
    "S-M6": ["ARR-10"],
    "S-N1": ["UNI-07"],
    "S-N2": ["UNI-02"],
    "S-N3": [],
    "S-N4": ["WIT-01"],
}

_client: Optional[OpenAI] = None


def _get_client():
    global _client
    if _client is None:
        _client = OpenAI(api_key=LLM_API_KEY, base_url=LLM_BASE_URL)
    return _client


def _call(system: str, user: str, max_tokens: int = 4000,
          temperature: float = 0.0, response_json: bool = True) -> str:
    """OpenAI-compatible chat completion (DeepSeek, NVIDIA NIM, etc.)."""
    for attempt in range(3):
        try:
            kwargs = dict(
                model=LLM_MODEL,
                messages=[{"role": "system", "content": system},
                          {"role": "user", "content": user}],
                temperature=temperature,
                max_tokens=max_tokens,
            )
            if response_json and attempt == 0:
                kwargs["response_format"] = {"type": "json_object"}
            elif response_json and attempt == 1:
                # Some endpoints reject json_object — retry plain completion
                pass
            resp = _get_client().chat.completions.create(**kwargs, timeout=180)
            return resp.choices[0].message.content or ""
        except Exception as e:
            log_action("judgment_analyzer", "ERROR", f"attempt {attempt+1}: {e}")
            if attempt < 2:
                time.sleep(1)
    return ""


def _parse_json(text: str) -> dict:
    """Parse JSON from LLM response with cleanup."""
    if not text:
        return {}
    clean = text.strip().lstrip("```json").lstrip("```").rstrip("```").strip()
    try:
        return json.loads(clean)
    except json.JSONDecodeError:
        return {}


def _truncate(text: str, max_chars: int = None) -> str:
    if max_chars is None:
        max_chars = MAX_TEXT_FOR_AI
    if len(text) <= max_chars:
        return text
    half = max_chars // 2
    return text[:half] + "\n[...]\n" + text[-half:]


def _regex_metadata_hints(text: str) -> dict:
    """Cheap FIR/station/district/IO hints when the LLM returns empty JSON."""
    out: dict = {}
    if not text or len(text.strip()) < 40:
        return out

    for pat in (
        r"(?:FIR|फ़?आई\.?\s*आर|एफ़?\s*आई\s*आर)[^\n\d]{0,28}(\d+\s*/\s*\d{2,4})",
        r"(?:अपराध|गुनाह)\s*(?:क्रमांक|संख्या)?[^\n\d]{0,18}(\d+\s*/\s*\d{2,4})",
    ):
        m = re.search(pat, text[:12000], re.I)
        if m:
            out["fir_number"] = re.sub(r"\s+", "", m.group(1))
            break

    m = re.search(
        r"(?:थाना|P\.?\s*S\.?|Police\s*Station)[^\n]{0,6}[:\-]?\s*"
        r"([^\n,।]{2,90}?)(?=[\n,।]|$)",
        text[:12000],
        re.I,
    )
    if m:
        out["police_station"] = m.group(1).strip()

    m = re.search(
        r"(?:जिला|District)[^\n]{0,6}[:\-]?\s*"
        r"([^\n,।]{2,70}?)(?=[\n,।]|$)",
        text[:12000],
        re.I,
    )
    if m:
        out["district"] = m.group(1).strip()

    m = re.search(
        r"(?:IO|I/O|विवेचना\s*अधिकारी|Investigating\s*Officer)[^\n]{0,10}[:\-]?\s*"
        r"([^\n,।]{3,100}?)(?=[\n,।]|$)",
        text[:12000],
        re.I,
    )
    if m:
        out["io_name"] = m.group(1).strip()

    m = re.search(
        r"(?:Cr\.?\s*(?:Appeal|Revision)|क्रिमिनल|अपील)[^\n]{0,40}?(\d+\s*/\s*\d{2,4})",
        text[:6000],
        re.I,
    )
    if m:
        out["case_id_court"] = m.group(0).strip()[:120]

    for pat in (
        r"(?:दिनांक|dated|Date\s*of\s*judgment)[^\d]{0,12}(\d{1,2}[\-/]\d{1,2}[\-/]\d{2,4})",
        r"(\d{1,2}\s+(?:जनवरी|फरवरी|मार्च|अप्रैल|मई|जून|जुलाई|अगस्त|सितंबर|अक्टूबर|नवंबर|दिसंबर)\s*,?\s*\d{4})",
    ):
        m = re.search(pat, text[:14000], re.I)
        if m:
            out["judgment_date"] = m.group(1).strip()
            break

    m = re.search(
        r"C\s*N\s*R[^\w]{0,30}([A-Za-z]{2}\s*\d{2}-\d{4}-\d{4}-\d{3}-\d{3}-\d{3}-\d{3})",
        text[:12000],
        re.I,
    )
    if m:
        out["cnr"] = re.sub(r"\s+", "", m.group(1).strip())

    m = re.search(
        r"(?:Court\s*of|न्यायालया\s*(?:के\s*)?(?:माननीय)|के\s*माननीय)[^\n]{0,80}?(\n[^\n]{3,120})?",
        text[:6000],
        re.I,
    )
    if m:
        frag = (m.group(0) or "").strip()
        if len(frag) > 12:
            out["court_name_hint"] = frag[:200]

    low = text.lower()
    if any(k in text for k in ("दोषमुक्त", "बरी कर", "बरी किया", "रीक्षा से बरी")) or "acquittal" in low:
        out["verdict"] = "acquittal"
    elif any(k in text for k in ("दोषी ठहर", "दोषसिद्ध", "सज़ा सुनाई")) or "convicted" in low:
        out["verdict"] = "conviction"

    return out


def extract_metadata(text: str) -> dict:
    """
    Extract case metadata from judgment text using AI.
    Chunks long documents and merges results.
    """
    chunks = chunk_text(text) if is_long_document(text) else [text]

    all_metadata = []
    for chunk in chunks:
        system = (
            "You extract structured metadata from Indian court judgments. "
            "Documents may be in Hindi, English, or mixed (Hinglish). "
            "Output valid JSON only. Use null for absent values. "
            "Do not guess or fabricate information."
        )
        user = (
            "Extract the following metadata from this Indian court judgment:\n"
            '{\n'
            '  "case_id_court": "court case number (e.g., Sessions Case No. XX/YYYY)",\n'
            '  "cnr": "CNR number if stated",\n'
            '  "court_name": "name/designation of the court",\n'
            '  "judge_name": "presiding judge name",\n'
            '  "fir_number": "FIR number (e.g., FIR No. XX/YYYY)",\n'
            '  "police_station": "police station name",\n'
            '  "district": "district name",\n'
            '  "io_name": "investigating officer name",\n'
            '  "accused_name": "primary accused name(s), comma-separated if multiple",\n'
            '  "judgment_date": "judgment / decision date",\n'
            '  "verdict": "acquittal or conviction"\n'
            '}\n\n'
            f'TEXT:\n"""\n{chunk}\n"""'
        )
        raw = _call(system, user, max_tokens=1500)
        parsed = _parse_json(raw)
        if parsed:
            all_metadata.append(parsed)

    # Merge: take first non-null value for each field
    merged = {}
    for meta in all_metadata:
        for key in ["case_id_court", "cnr", "court_name", "judge_name", "fir_number",
                     "police_station", "district", "io_name", "accused_name",
                     "judgment_date", "verdict"]:
            if key not in merged or not merged.get(key):
                val = meta.get(key)
                if val and str(val).strip() and str(val).strip().lower() != "null":
                    merged[key] = val

    hints = _regex_metadata_hints(text)
    for key in ["case_id_court", "cnr", "fir_number", "police_station",
                "district", "io_name", "judgment_date", "verdict"]:
        if not merged.get(key) and hints.get(key):
            merged[key] = hints[key]

    if not merged.get("court_name") and hints.get("court_name_hint"):
        merged["court_name"] = hints["court_name_hint"]

    return merged


def extract_failures_llm_from_judgment(text: str, max_items: int = 24) -> list[SamikshaFailure]:
    """
    LLM-only extraction of court-stated investigation flaws when catalogue
    phrases do not match real judgment wording.
    """
    if not text or len(text.strip()) < 120:
        return []
    body = _truncate(text, max_chars=min(28000, MAX_TEXT_FOR_AI * 4))
    system = (
        "You analyze Indian criminal court judgments (Hindi, English, mixed). "
        "Extract ONLY shortcomings the court explicitly attributes to police "
        "investigation, evidence handling, witnesses, procedure, or prosecution. "
        "Each item must be supported by a verbatim quote from the judgment. "
        "Output valid JSON only. Use Hindi for title_hi and reason_hi. "
        "If none exist, return {\"flaws\":[]}."
    )
    user = (
        "Schema:\n"
        '{"flaws":[{"severity":"critical|major|minor",'
        '"title_hi":"शीर्षक",'
        '"title_en":"English title",'
        '"court_quote":"≤380 chars exact excerpt",'
        '"reason_hi":"एक वाक्य"}]}\n'
        f"Max {max_items} items; omit duplicates.\n\n"
        f"TEXT:\n\"\"\"\n{body}\n\"\"\""
    )
    raw = _call(system, user, max_tokens=8000)
    data = _parse_json(raw)
    flaws = data.get("flaws") or []
    out: list[SamikshaFailure] = []
    for i, item in enumerate(flaws[:max_items]):
        if not isinstance(item, dict):
            continue
        raw_sev = (item.get("severity") or "major").lower()
        if raw_sev == "critical":
            sev: Severity = "critical"
        elif raw_sev == "minor":
            sev = "minor"
        else:
            sev = "major"
        quote = (item.get("court_quote") or "").strip()
        if len(quote) < 12:
            continue
        th = (item.get("title_hi") or item.get("title_en") or "").strip()
        if not th:
            continue
        out.append(
            SamikshaFailure(
                code=f"J-AI-{i+1:02d}",
                severity=sev,  # type: ignore[arg-type]
                title_hi=th,
                title_en=(item.get("title_en") or th).strip(),
                description_hi=(item.get("reason_hi") or "").strip()
                or "न्यायालय द्वारा निष्कर्षित कमी।",
                court_statement=quote[:900],
                ai_confirmed=True,
                ai_confidence=0.78,
                mapped_sop_ids=[],
            )
        )
    log_action("judgment_analyzer", "OK", f"LLM flaws extracted: {len(out)}")
    return out


def extract_court_reasoning(text: str) -> str:
    """
    Extract court's reasoning/analysis section with chain-of-thought.
    Returns structured reasoning text in Hindi.
    """
    chunks = chunk_text(text) if is_long_document(text) else [text]

    all_reasoning_parts = []

    for i, chunk in enumerate(chunks):
        system = (
            "You are analyzing an Indian court judgment. "
            "Your task is to extract ONLY the sections where the court "
            "explains its findings about investigation failures, "
            "police procedural errors, or reasons for acquittal. "
            "Extract verbatim text in the original language (Hindi/English). "
            "Do NOT summarize. Do NOT add commentary. "
            "Return structured JSON output."
        )

        user = (
            f"Extract court reasoning from this judgment chunk (part {i+1}):\n\n"
            "For each finding, identify:\n"
            "1. The court's specific observation\n"
            "2. The investigation/procedure failure being described\n"
            "3. The exact text from the judgment\n\n"
            "Output format:\n"
            '{\n'
            '  "findings": [\n'
            '    {\n'
            '      "observation": "court observation in Hindi/English",\n'
            '      "failure_type": "investigation/evidence/procedure/witness/other",\n'
            '      "exact_text": "verbatim text from judgment"\n'
            '    }\n'
            '  ]\n'
            '}\n\n'
            f'TEXT:\n"""\n{chunk}\n"""'
        )

        raw = _call(system, user, max_tokens=4000)
        parsed = _parse_json(raw)
        findings = parsed.get("findings", [])
        for f_item in findings:
            exact = f_item.get("exact_text", "").strip()
            if exact:
                all_reasoning_parts.append(exact)

    # Combine all reasoning parts
    combined = "\n\n".join(all_reasoning_parts)
    if not combined:
        combined = _truncate(text)

    log_action("judgment_analyzer", "OK",
               f"Extracted reasoning: {len(combined)} chars from {len(chunks)} chunks")
    return combined


def _rule_based_matches(reasoning_text: str) -> list[SamikshaFailure]:
    """
    Rule-based failure matching against predefined phrases.
    Returns list of SamikshaFailure objects with base confidence.
    """
    text_lower = reasoning_text.lower()
    matched = []
    seen_codes = set()

    for fdef in _ALL_FAILURES:
        if fdef["code"] in seen_codes:
            continue
        for phrase in fdef["phrases"]:
            if phrase.lower() in text_lower:
                idx = text_lower.find(phrase.lower())
                snippet = reasoning_text[max(0, idx - 50):idx + len(phrase) + 100].strip()
                sop_ids = SOP_FAILURE_MAPPING.get(fdef["code"], [])
                
                seen_codes.add(fdef["code"])
                matched.append(SamikshaFailure(
                    code=fdef["code"],
                    severity=fdef["severity"],
                    title_hi=fdef["title_hi"],
                    title_en=fdef["title_en"],
                    description_hi=f"न्यायालय ने पाया: {fdef['title_hi']}",
                    court_statement=snippet,
                    ai_confirmed=False,
                    ai_confidence=0.5,
                    mapped_sop_ids=sop_ids,
                ))
                break  # One match per failure type

    log_action("judgment_analyzer", "OK",
               f"Rule-based: {len(matched)} failures matched")
    return matched


def _ai_confirm_failures(reasoning_text: str, rule_matches: list[SamikshaFailure],
                         metadata: dict) -> list[SamikshaFailure]:
    """
    AI-based confirmation of rule-matched failures.
    Uses structured prompt to confirm/reject each candidate.
    """
    if not rule_matches:
        return rule_matches

    truncated_reasoning = _truncate(reasoning_text, max_chars=MAX_TEXT_FOR_AI)

    candidates_text = "\n".join(
        f"{i+1}. [{f.code}] {f.title_hi} (severity: {f.severity})"
        for i, f in enumerate(rule_matches)
    )

    system = (
        "You are a senior police compliance reviewer analyzing court judgments. "
        "Your task is to confirm or reject potential police investigation failures "
        "that the court has identified. "
        "Respond ONLY in Hindi. Output valid JSON. "
        "Be conservative - only confirm failures clearly supported by the judgment text."
    )

    user = (
        "नीचे दिए गए संभावित पुलिस विफलताओं की सूची है। "
        "न्यायालय के निर्णय पाठ के आधार पर प्रत्येक की पुष्टि या अस्वीकार करें।\n\n"
        f"संभावित विफलताएं:\n{candidates_text}\n\n"
        "प्रत्येक के लिए बताएं:\n"
        "- confirmed: true/false (क्या न्यायालय ने स्पष्ट रूप से यह कमी बताई है?)\n"
        "- confidence: 0.0-1.0 (आपका विश्वास स्तर)\n"
        "- court_quote: न्यायालय का सटीक वाक्य जो इस विफलता को सिद्ध करता है\n"
        "- reasoning_hi: हिंदी में 1-2 वाक्य में स्पष्टीकरण\n\n"
        "Output format:\n"
        '{\n'
        '  "confirmations": [\n'
        '    {\n'
        '      "code": "S-C1",\n'
        '      "confirmed": true,\n'
        '      "confidence": 0.85,\n'
        '      "court_quote": "original court text snippet",\n'
        '      "reasoning_hi": "हिंदी में स्पष्टीकरण"\n'
        '    }\n'
        '  ]\n'
        '}\n\n'
        "महत्वपूर्ण: केवल उन्हीं विफलताओं की पुष्टि करें जो न्यायालय के पाठ में "
        "स्पष्ट रूप से उल्लिखित हैं। अनुमान न लगाएं।\n\n"
        f"न्यायालय निर्णय पाठ:\n\"\"\"\n{truncated_reasoning}\n\"\"\""
    )

    raw = _call(system, user, max_tokens=3000)
    data = _parse_json(raw)
    confirmations = data.get("confirmations", [])

    conf_map = {}
    for c in confirmations:
        code = c.get("code", "")
        conf_map[code] = {
            "confirmed": c.get("confirmed", False),
            "confidence": c.get("confidence", 0.0),
            "court_quote": c.get("court_quote", ""),
            "reasoning": c.get("reasoning_hi", ""),
        }

    updated = []
    for f in rule_matches:
        ai = conf_map.get(f.code, {})
        if ai.get("confirmed", False) and ai.get("confidence", 0) >= FAILURE_AI_CONFIRM_MIN_CONF:
            updated.append(SamikshaFailure(
                code=f.code,
                severity=f.severity,
                title_hi=f.title_hi,
                title_en=f.title_en,
                description_hi=ai.get("reasoning", f.description_hi),
                court_statement=ai.get("court_quote", f.court_statement),
                ai_confirmed=True,
                ai_confidence=ai.get("confidence", 0.0),
                mapped_sop_ids=f.mapped_sop_ids,
            ))
        elif ai.get("confirmed", False):
            # AI confirmed but low confidence - keep with original
            updated.append(SamikshaFailure(
                code=f.code,
                severity=f.severity,
                title_hi=f.title_hi,
                title_en=f.title_en,
                description_hi=f.description_hi,
                court_statement=f.court_statement,
                ai_confirmed=False,
                ai_confidence=ai.get("confidence", 0.0),
                mapped_sop_ids=f.mapped_sop_ids,
            ))
        # else: AI rejected, skip this failure

    log_action("judgment_analyzer", "OK",
               f"AI confirmation: {len(updated)}/{len(rule_matches)} confirmed")
    return updated


def _calculate_confidence(failures: list[SamikshaFailure], reasoning_text: str,
                          ocr_quality: str) -> float:
    """
    Calculate overall confidence score for the analysis.
    Factors: OCR quality, AI confirmation rate, reasoning completeness.
    """
    base = 1.0

    ocr_penalties = {"good": 0.0, "moderate": 0.15, "poor": 0.30, "critical": 0.50}
    base -= ocr_penalties.get(ocr_quality, 0.20)

    if len(reasoning_text) < JUDGMENT_REASONING_MIN_WORDS * 5:
        base -= 0.15

    if failures:
        ai_confirmed = sum(1 for f in failures if f.ai_confirmed)
        if len(failures) > 0:
            ai_confirmed_ratio = ai_confirmed / len(failures)
            base -= (1 - ai_confirmed_ratio) * 0.15
        avg_conf = sum(f.ai_confidence for f in failures) / len(failures)
        if avg_conf < 0.6:
            base -= 0.10

    if not failures:
        base -= 0.30

    return max(0.0, min(1.0, round(base, 2))) * 100  # Return as percentage


def _call_llm(system: str, user: str, max_tokens: int = 1500,
              temperature: float = 0.1, response_json: bool = False) -> str:
    """Simplified LLM call for draft mail (no JSON response required)."""
    return _call(system, user, max_tokens=max_tokens, temperature=temperature, response_json=response_json)


def generate_draft_mail(failures: list[SamikshaFailure], metadata: dict,
                        lang: str = "hi") -> str:
    """Generate official notice draft in police Hindi or English."""
    if not failures:
        return ""

    station = metadata.get("police_station", "थाना")
    district = metadata.get("district", "")
    io_name = metadata.get("io_name", "")
    fir = metadata.get("fir_number", "")
    case_id = metadata.get("case_id_court", "")

    fail_lines = "\n".join(
        f"{i+1}. [{f.code}] {f.title_hi} — स्तर: {f.severity.upper()}"
        for i, f in enumerate(failures)
    )

    if lang == "hi":
        system = (
            "आप एक वरिष्ठ पुलिस अधिकारी हैं। "
            "आधिकारिक पुलिस हिंदी में नोटिस लिखें। संक्षिप्त और पेशेवर भाषा।"
        )
        user = (
            f"थाना {station} को आधिकारिक नोटिस तैयार करें।\n\n"
            f"FIR क्रमांक: {fir}\nकेस: {case_id}\n"
            f"थाना: {station}, जिला: {district}\nIO: {io_name}\n\n"
            f"न्यायालय द्वारा पाई गई कमियां:\n{fail_lines}\n\n"
            "प्रारूप: विषय, संबोधन, कमियों का विवरण, सुधार हेतु निर्देश, समापन, हस्ताक्षर।"
        )
    else:
        system = "You are a senior police officer writing an official notice. Professional English."
        user = (
            f"Draft official notice to PS {station}\n\n"
            f"FIR: {fir}\nCase: {case_id}\n"
            f"Station: {station}, District: {district}\nIO: {io_name}\n\n"
            f"Court-identified failures:\n{fail_lines}\n\n"
            "Include: subject, salutation, failure details, corrective instructions, closing."
        )

    try:
        resp = _call_llm(system, user, max_tokens=1500, temperature=0.1, response_json=False)
        return resp
    except Exception as e:
        log_action("judgment_analyzer", "ERROR", f"mail draft: {e}")
        return ""