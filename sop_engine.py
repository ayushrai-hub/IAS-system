"""
sop_engine.py — Node 3
Rule-based SOP checks. No AI. Wide parameters.
Negative detection. Context window matching.
"""
import json, re
from pathlib import Path
from config import (SOP_JSON, CRIME_GROUP_MAP, KEYWORD_WINDOW,
                    PASS, FAIL, CANNOT_VERIFY, INSUFFICIENT)
from models import TaggedSection, CheckResult

# Load checks once
with open(SOP_JSON, encoding="utf-8") as f:
    _DB = json.load(f)
_CHECKS = {c["check_id"]: c for c in _DB["checks"]}

def _text_for_check(check:dict, sections:list[TaggedSection]) -> str:
    targets = check.get("section_target", ["general"])
    parts   = []
    for s in sections:
        if s.section_type in targets and s.status != "MISSING":
            parts.append(s.text)
    # Fallback to general
    if not parts:
        for s in sections:
            if s.section_type == "general":
                parts.append(s.text)
                break
    return " ".join(parts).lower()

def _has_negative(text_lower:str, negatives:list[str]) -> tuple[bool, str]:
    for phrase in negatives:
        if phrase.lower() in text_lower:
            return True, phrase
    return False, ""

def _has_keyword_group(text_lower:str, group:list[str]) -> tuple[bool, str]:
    for kw in group:
        if kw.lower() in text_lower:
            return True, kw
    return False, ""

def _context_check(text_lower:str, kw:str, must_nearby:list[str], window:int) -> bool:
    """Check if supporting keywords appear within window chars of main keyword."""
    idx = text_lower.find(kw.lower())
    if idx == -1: return False
    region = text_lower[max(0,idx-window):idx+len(kw)+window]
    return any(m.lower() in region for m in must_nearby)

def _snippet(text:str, keyword:str, window:int=120) -> str:
    idx = text.lower().find(keyword.lower())
    if idx == -1: return ""
    s = max(0, idx-40)
    e = min(len(text), idx+len(keyword)+80)
    return text[s:e].strip()

def run_check(check_id:str, sections:list[TaggedSection],
              section_flags:dict) -> CheckResult:
    check = _CHECKS.get(check_id)
    if not check:
        return CheckResult(check_id=check_id, sop_number=0, group="A",
                           title_hi="Unknown", title_en="Unknown",
                           severity="minor", outcome=INSUFFICIENT,
                           reason_hi="चेक परिभाषा नहीं मिली।")

    text     = _text_for_check(check, sections)
    text_raw = _text_for_check(check, sections)  # for snippet

    # If section is MISSING → CANNOT_VERIFY
    for tgt in check.get("section_target", []):
        if tgt != "general" and section_flags.get(tgt) == "MISSING":
            return CheckResult(
                check_id=check_id, sop_number=check["sop_number"],
                group=check["group"], title_hi=check["title_hi"],
                title_en=check["title_en"], severity=check["severity"],
                outcome=CANNOT_VERIFY,
                reason_hi=f"अनुभाग '{tgt}' दस्तावेज़ में अनुपस्थित है।",
                suggestion_hi=check.get("suggestion_hi",""),
                confidence=40,
            )

    # Negative detection — direct FAIL
    neg_hit, neg_phrase = _has_negative(text, check.get("keywords_negative",[]))
    if neg_hit:
        return CheckResult(
            check_id=check_id, sop_number=check["sop_number"],
            group=check["group"], title_hi=check["title_hi"],
            title_en=check["title_en"], severity=check["severity"],
            outcome=FAIL,
            reason_hi=f"नकारात्मक वाक्यांश मिला: '{neg_phrase}'",
            evidence_snippet=_snippet(text_raw, neg_phrase),
            suggestion_hi=check.get("suggestion_hi",""),
            confidence=90,
        )

    # Keyword groups — all groups must match
    required_groups = check.get("keywords_required", [])
    if not required_groups:
        outcome = CANNOT_VERIFY if check.get("always_ai") else FAIL
        return CheckResult(
            check_id=check_id, sop_number=check["sop_number"],
            group=check["group"], title_hi=check["title_hi"],
            title_en=check["title_en"], severity=check["severity"],
            outcome=outcome,
            reason_hi="कोई keyword नियम परिभाषित नहीं।",
            suggestion_hi=check.get("suggestion_hi",""),
        )

    missed = []
    first_match = ""
    first_kw    = ""

    for group in required_groups:
        found, kw = _has_keyword_group(text, group)
        if found:
            if not first_match:
                first_match = _snippet(text_raw, kw)
                first_kw = kw
        else:
            missed.append(group[0] if group else "?")

    if not missed:
        # All groups matched — PASS
        # But if always_ai, mark CANNOT_VERIFY so AI confirms
        if check.get("always_ai"):
            return CheckResult(
                check_id=check_id, sop_number=check["sop_number"],
                group=check["group"], title_hi=check["title_hi"],
                title_en=check["title_en"], severity=check["severity"],
                outcome=CANNOT_VERIFY,
                reason_hi="Keyword मिला — AI से अर्थ सत्यापन।",
                evidence_snippet=first_match,
                suggestion_hi=check.get("suggestion_hi",""),
                confidence=75,
            )
        return CheckResult(
            check_id=check_id, sop_number=check["sop_number"],
            group=check["group"], title_hi=check["title_hi"],
            title_en=check["title_en"], severity=check["severity"],
            outcome=PASS,
            reason_hi="सभी आवश्यक बिंदु दस्तावेज़ में मिले।",
            evidence_snippet=first_match,
            suggestion_hi="",
            confidence=85,
        )
    else:
        # Some groups missed
        outcome = CANNOT_VERIFY if check.get("always_ai") else FAIL
        return CheckResult(
            check_id=check_id, sop_number=check["sop_number"],
            group=check["group"], title_hi=check["title_hi"],
            title_en=check["title_en"], severity=check["severity"],
            outcome=outcome,
            reason_hi=f"ये बिंदु नहीं मिले: {', '.join(missed)}",
            suggestion_hi=check.get("suggestion_hi",""),
            confidence=80 if outcome==FAIL else 60,
        )

def run_sop_engine(crime_type:str, phase:str,
                   sections:list[TaggedSection],
                   section_flags:dict) -> list[CheckResult]:
    groups = CRIME_GROUP_MAP.get(crime_type, ["A"])
    results = []
    for check in _DB["checks"]:
        if check["group"] not in groups: continue
        if check["phase"] not in (phase, "both"): continue
        results.append(run_check(check["check_id"], sections, section_flags))
    return results