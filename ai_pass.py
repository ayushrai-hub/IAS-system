"""
ai_pass.py — Node 4
Single batch DeepSeek call for all CANNOT_VERIFY + always_ai checks.
Output: Police Hindi only. No English in reasons.
"""
import json, time
from pathlib import Path
from typing import Optional
from openai import OpenAI
from config import DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, DEEPSEEK_MODEL, MAX_TEXT_FOR_AI
from models import CheckResult, TaggedSection
from db import log_action

_client: Optional[OpenAI] = None

def _get_client():
    global _client
    if _client is None:
        _client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url=DEEPSEEK_BASE_URL)
    return _client

def _case_text(sections:list[TaggedSection]) -> str:
    parts = []
    for s in sections:
        if s.status != "MISSING":
            parts.append(f"[{s.section_type.upper()}]\n{s.text}")
    text = "\n\n".join(parts)
    if len(text) > MAX_TEXT_FOR_AI:
        half = MAX_TEXT_FOR_AI // 2
        text = text[:half] + "\n[...]\n" + text[-half:]
    return text

def _call_batch(prompt:str) -> str:
    for attempt in range(2):
        try:
            kwargs = dict(
                model=DEEPSEEK_MODEL,
                messages=[
                    {"role":"system","content":(
                        "आप एक वरिष्ठ पुलिस अनुपालन समीक्षक हैं। "
                        "केवल हिंदी में उत्तर दें। अंग्रेजी का उपयोग बिल्कुल न करें। "
                        "केवल दिए गए केस टेक्स्ट का उपयोग करें। "
                        "जो टेक्स्ट में नहीं है उसे मत मानें। "
                        "Valid JSON output करें।"
                    )},
                    {"role":"user","content":prompt}
                ],
                temperature=0.0, max_tokens=3000,
            )
            if attempt == 0:
                kwargs["response_format"] = {"type":"json_object"}
            resp = _get_client().chat.completions.create(**kwargs)
            content = resp.choices[0].message.content or ""
            log_action("ai_pass","OK",f"len={len(content)}")
            return content
        except Exception as e:
            log_action("ai_pass","ERROR",f"attempt {attempt+1}: {e}")
            if attempt == 0: time.sleep(1)
    return ""

def _parse(text:str) -> dict:
    if not text: return {}
    c = text.strip().lstrip("```json").lstrip("```").rstrip("```").strip()
    try: return json.loads(c)
    except: return {}

def run_ai_pass(results:list[CheckResult],
                sections:list[TaggedSection],
                fhash:str = "",
                audit_folder:str = "") -> list[CheckResult]:
    """
    Send all CANNOT_VERIFY checks in one batch call.
    Returns updated results list.
    """
    to_verify = [
        r for r in results
        if (
            r.outcome == "CANNOT_VERIFY"
            or
            (r.severity == "critical" and not r.ai_reviewed)
        )
    ]
    if not to_verify:
        return results

    case_text = _case_text(sections)

    # Build numbered list prompt
    checks_list = ""
    for i, r in enumerate(to_verify, 1):
        checks_list += (
            f"{i}. [{r.check_id}] {r.title_hi}\n"
            f"   जांचना है: {r.reason_hi}\n"
        )

    prompt = (
        "नीचे दिए गए जांच बिंदुओं को केस टेक्स्ट के आधार पर सत्यापित करें।\n"
        "प्रत्येक के लिए निर्णय करें: PASS / FAIL / CANNOT_VERIFY\n"
        "कारण 2-3 वाक्य में पुलिस हिंदी में लिखें।\n"
        "टेक्स्ट में जो नहीं मिला उसे CANNOT_VERIFY दें।\n\n"
        "जांच बिंदु:\n"
        f"{checks_list}\n"
        "Output format (JSON):\n"
        '{"results": ['
        '{"check_id":"...","verdict":"PASS|FAIL|CANNOT_VERIFY",'
        '"reason_hi":"हिंदी में 2-3 वाक्य","evidence_snippet":"टेक्स्ट से सटीक वाक्यांश या null"}'
        "]}\n\n"
        f"केस टेक्स्ट:\n\"\"\"\n{case_text}\n\"\"\""
    )

    raw     = _call_batch(prompt)
    data    = _parse(raw)
    ai_results = data.get("results", [])

    # 🔥 NEW: Persist AI analysis for audit trail
    if audit_folder:
        analysis_path = Path(audit_folder) / "ai_analysis.json"
        with open(analysis_path, "w", encoding="utf-8") as f:
            json.dump(ai_results, f, ensure_ascii=False, indent=2)
    elif fhash:
        Path("storage/ai_analysis").mkdir(parents=True, exist_ok=True)
        with open(f"storage/ai_analysis/{fhash}.json", "w", encoding="utf-8") as f:
            json.dump(ai_results, f, ensure_ascii=False, indent=2)

    # Map back by check_id
    ai_map = {r.get("check_id"):r for r in ai_results if isinstance(r,dict)}

    updated = []
    for r in results:
        # Check if this result was sent for AI verification
        if r not in to_verify:
            updated.append(r)
            continue
        ai = ai_map.get(r.check_id)
        if not ai:
            r.ai_reviewed = True
            updated.append(r)
            continue
        verdict = (ai.get("verdict") or "CANNOT_VERIFY").upper()
        if verdict not in ("PASS","FAIL","CANNOT_VERIFY"):
            verdict = "CANNOT_VERIFY"
        r.outcome          = verdict
        r.reason_hi        = ai.get("reason_hi") or r.reason_hi
        r.evidence_snippet = ai.get("evidence_snippet") or r.evidence_snippet
        r.ai_reviewed      = True
        updated.append(r)

    log_action("ai_pass","OK",
               f"verified={len(to_verify)} pass={sum(1 for r in updated if r.outcome=='PASS')}")
    return updated