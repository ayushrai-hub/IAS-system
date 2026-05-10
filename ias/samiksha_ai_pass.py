"""
samiksha_ai_pass.py — LLM extraction of court-stated investigative / prosecutorial failures.

Uses the supervisory Samiksha judgment prompts (system + user). Parses a JSON array response;
chunks long OCR text and merges results with deduplication.
"""
from __future__ import annotations

import json
import re
import time
from typing import Any, Optional

from openai import OpenAI

from .chunker import chunk_text, is_long_document
from .config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL, MAX_TEXT_FOR_AI
from .db import log_action
from .models import SamikshaFailure, Severity

SAMIKSHA_JUDGMENT_SYSTEM = """You are a senior legal-forensic analyst embedded in an Indian police supervisory audit system.
You read Hindi and English court judgments. You extract every instance where the court
criticises, questions, or finds fault with: (a) police investigation conduct, (b) IO
(Investigating Officer) actions or omissions, (c) evidence collection, preservation, or
chain-of-custody, (d) witness handling or statement recording, (e) FSL/DNA/medical report
delays or procedural violations, (f) chargesheet quality, (g) prosecution conduct.

You do NOT infer failures — you only extract failures that the court itself has explicitly
stated or strongly implied in its judgment text. For each failure, you cite the paragraph
or page reference from the judgment.

Respond ONLY in the following JSON array. No preamble. No markdown fences."""

SAMIKSHA_JUDGMENT_USER_PREFIX = """Below is the OCR text of a court judgment. Extract all investigative and prosecutorial
failures as identified by the court. Return a JSON array where each element has:

{
  "failure_code": "<AUTO: e.g. INV-001, EVID-002, WITN-003, PROS-004>",
  "category": "<one of: Investigation | Evidence | Witness | Prosecution | FSL | IO_Conduct>",
  "severity": "<Critical | High | Medium>",
  "hindi_description": "<2-3 sentence Hindi summary of the failure as the court described it>",
  "english_description": "<2-3 sentence English summary>",
  "court_paragraph_ref": "<paragraph number or page reference from the judgment, e.g. Para 15, Page 13>",
  "court_quote_hint": "<a 5-10 word fragment from the judgment that anchors this finding — do NOT reproduce full sentences>",
  "responsible_actor": "<IO | SHO | FSL | Prosecution | Investigation Team | Unspecified>",
  "remediation_hint": "<one sentence on what correct SOP procedure should have been>"
}

OCR TEXT:
"""

_client: Optional[OpenAI] = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(api_key=LLM_API_KEY, base_url=LLM_BASE_URL)
    return _client


def _map_severity(raw: str) -> Severity:
    s = (raw or "").strip().lower()
    if s == "critical":
        return "critical"
    if s == "medium":
        return "minor"
    return "major"


def _parse_json_array(raw: str) -> list[dict[str, Any]]:
    if not raw or not raw.strip():
        return []
    t = raw.strip()
    t = re.sub(r"^```(?:json)?\s*", "", t, flags=re.I)
    t = re.sub(r"\s*```\s*$", "", t)
    t = t.strip()
    try:
        data = json.loads(t)
        if isinstance(data, list):
            return [x for x in data if isinstance(x, dict)]
        if isinstance(data, dict):
            inner = data.get("failures") or data.get("items") or data.get("results")
            if isinstance(inner, list):
                return [x for x in inner if isinstance(x, dict)]
    except json.JSONDecodeError:
        pass
    # Brace/bracket slice fallback
    start = t.find("[")
    end = t.rfind("]")
    if start >= 0 and end > start:
        try:
            data = json.loads(t[start : end + 1])
            if isinstance(data, list):
                return [x for x in data if isinstance(x, dict)]
        except json.JSONDecodeError:
            pass
    return []


def _call_llm_chunk(chunk_text_body: str, chunk_label: str) -> list[dict[str, Any]]:
    user = SAMIKSHA_JUDGMENT_USER_PREFIX + chunk_text_body.strip() + "\n"
    for attempt in range(3):
        try:
            kwargs: dict[str, Any] = dict(
                model=LLM_MODEL,
                messages=[
                    {"role": "system", "content": SAMIKSHA_JUDGMENT_SYSTEM},
                    {"role": "user", "content": user},
                ],
                temperature=0.0,
                max_tokens=8000,
            )
            if attempt == 0:
                kwargs["response_format"] = {"type": "json_object"}
                user_wrapped = (
                    'Return a JSON object with a single key "failures" whose value is '
                    "an array of failure objects as specified below (same schema per element).\n\n"
                    + user
                )
                kwargs["messages"][1]["content"] = user_wrapped
            else:
                kwargs.pop("response_format", None)
                kwargs["messages"][1]["content"] = user

            resp = _get_client().chat.completions.create(**kwargs, timeout=180)
            content = (resp.choices[0].message.content or "").strip()
            if attempt == 0:
                try:
                    obj = json.loads(
                        content.lstrip("```json").lstrip("```").rstrip("```").strip()
                    )
                    arr = obj.get("failures") if isinstance(obj, dict) else None
                    if isinstance(arr, list):
                        log_action(
                            "samiksha_ai_pass",
                            "OK",
                            f"{chunk_label}: {len(arr)} items (json_object wrapper)",
                        )
                        return [x for x in arr if isinstance(x, dict)]
                except json.JSONDecodeError:
                    pass
            items = _parse_json_array(content)
            if items:
                log_action(
                    "samiksha_ai_pass",
                    "OK",
                    f"{chunk_label}: {len(items)} items",
                )
                return items
        except Exception as e:
            log_action(
                "samiksha_ai_pass",
                "WARN",
                f"{chunk_label} attempt {attempt + 1}: {e}",
            )
            if attempt < 2:
                time.sleep(1.2)
    return []


def _norm_key(item: dict[str, Any]) -> str:
    ref = (item.get("court_paragraph_ref") or "").strip().lower()
    en = (item.get("english_description") or "")[:120].strip().lower()
    hi = (item.get("hindi_description") or "")[:120].strip().lower()
    return ref + "|" + en + "|" + hi


def _dedupe(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for it in items:
        k = _norm_key(it)
        if k in seen:
            continue
        seen.add(k)
        out.append(it)
    return out


def _assign_codes(items: list[dict[str, Any]]) -> None:
    prefix_map = {
        "investigation": "INV",
        "evidence": "EVID",
        "witness": "WITN",
        "prosecution": "PROS",
        "fsl": "FSL",
        "io_conduct": "IO",
        "io conduct": "IO",
    }
    counts: dict[str, int] = {}
    for it in items:
        cat = (it.get("category") or "Investigation").strip()
        ck = cat.lower().replace(" ", "_")
        prefix = prefix_map.get(ck, "SAM")
        counts[prefix] = counts.get(prefix, 0) + 1
        n = counts[prefix]
        it["_normalized_code"] = f"{prefix}-{n:03d}"


def item_to_samiksha_failure(item: dict[str, Any], idx: int) -> SamikshaFailure:
    code = (item.get("failure_code") or "").strip() or item.get("_normalized_code") or f"SAM-{idx+1:03d}"
    hint = (item.get("court_quote_hint") or "").strip()
    pref = (item.get("court_paragraph_ref") or "").strip()
    ev_snip = " — ".join(x for x in (hint, pref) if x)
    hi_full = (item.get("hindi_description") or "").strip()
    en_full = (item.get("english_description") or "").strip()
    title_hi = hi_full[:200] + ("…" if len(hi_full) > 200 else "") if hi_full else en_full[:200]
    title_en = en_full[:280] + ("…" if len(en_full) > 280 else "") if en_full else title_hi
    return SamikshaFailure(
        code=code[:64],
        severity=_map_severity(str(item.get("severity") or "High")),
        title_hi=title_hi or code,
        title_en=title_en or title_hi,
        description_hi=hi_full or "न्यायालय द्वारा निष्कर्षित कमी।",
        court_statement=ev_snip[:900] if ev_snip else None,
        ai_confirmed=True,
        ai_confidence=0.85,
        mapped_sop_ids=[],
        category=(item.get("category") or "").strip() or None,
        court_paragraph_ref=pref or None,
        court_quote_hint=hint or None,
        responsible_actor=(item.get("responsible_actor") or "").strip() or None,
        suggestion_hi=(item.get("remediation_hint") or "").strip() or "",
    )


def extract_judgment_failures_structured(
    clean_text: str,
    max_chunks: int = 12,
) -> tuple[list[SamikshaFailure], list[dict[str, Any]]]:
    """
    Primary Samiksha AI pass: structured failures from full judgment OCR text.
    Returns (failures, raw_items_for_storage).
    """
    if not clean_text or len(clean_text.strip()) < 80:
        return [], []

    if is_long_document(clean_text):
        chunks = chunk_text(clean_text)
        texts = [c.get("text") or "" for c in chunks if (c.get("text") or "").strip()]
        texts = texts[:max_chunks]
    else:
        cap = min(len(clean_text), max(MAX_TEXT_FOR_AI * 5, 24000))
        texts = [clean_text[:cap]]

    raw_all: list[dict[str, Any]] = []
    for i, tx in enumerate(texts):
        label = f"chunk {i+1}/{len(texts)}"
        raw_all.extend(_call_llm_chunk(tx, label))

    merged = _dedupe(raw_all)
    _assign_codes(merged)

    failures = []
    for idx, it in enumerate(merged):
        fc = (it.get("failure_code") or "").strip()
        if fc:
            it["failure_code"] = fc
        elif it.get("_normalized_code"):
            it["failure_code"] = str(it["_normalized_code"])
        failures.append(item_to_samiksha_failure(it, idx))

    log_action(
        "samiksha_ai_pass",
        "OK",
        f"structured failures={len(failures)} from chunks={len(texts)}",
    )
    return failures, merged

