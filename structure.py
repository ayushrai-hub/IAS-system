"""
structure.py — Node 2
DeepSeek extracts metadata + tags text blocks by section.
Both outputs go forward to Node 3.
"""
import json, re
from typing import Optional
from openai import OpenAI
from config import (DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, DEEPSEEK_MODEL,
                    MAX_TEXT_FOR_AI, SECTION_CRIME_MAP, SECTION_TYPES)
from models import CaseMetadata, TaggedSection
from db import log_action

_client: Optional[OpenAI] = None

def _get_client():
    global _client
    if _client is None:
        _client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url=DEEPSEEK_BASE_URL)
    return _client

def _call(system:str, user:str) -> str:
    for attempt in range(2):
        try:
            kwargs = dict(model=DEEPSEEK_MODEL,
                          messages=[{"role":"system","content":system},
                                    {"role":"user","content":user}],
                          temperature=0.0, max_tokens=2000)
            if attempt == 0:
                kwargs["response_format"] = {"type":"json_object"}
            resp = _get_client().chat.completions.create(**kwargs)
            return resp.choices[0].message.content or ""
        except Exception as e:
            log_action("structure","ERROR",f"attempt {attempt+1}: {e}")
    return ""

def _parse(text:str) -> dict:
    if not text: return {}
    c = text.strip().lstrip("```json").lstrip("```").rstrip("```").strip()
    try:
        return json.loads(c)
    except:
        return {}

def _fallback_metadata(text: str, meta: dict) -> dict:
    import re

    if not meta.get("fir_number"):
        m = re.search(r"(FIR\s*No\.?\s*\d+/\d+)", text, re.IGNORECASE)
        if m:
            meta["fir_number"] = m.group(1)

    if not meta.get("police_station"):
        m = re.search(r"PS\s*[:\-]?\s*([A-Za-z ]+)", text)
        if m:
            meta["police_station"] = m.group(1).strip()

    return meta

def _truncate(text:str) -> str:
    if len(text) <= MAX_TEXT_FOR_AI: return text
    half = MAX_TEXT_FOR_AI // 2
    return text[:half] + "\n[...]\n" + text[-half:]

def _detect_crime(sections:list[str]) -> str:
    for s in sections:
        s_clean = s.lower().replace(" ","").replace("sec","")
        if "pocso" in s_clean or "POCSO" in s: return "pocso"
        for code, crime in SECTION_CRIME_MAP.items():
            if code in s_clean: return crime
    return "unknown"

def extract_structure(clean_text:str) -> dict:
    """
    Returns: {metadata: CaseMetadata, sections: list[TaggedSection], crime_type: str}
    """
    text = _truncate(clean_text)

    system = (
        "You extract structured data from Indian police chargesheets. "
        "Documents are in Hindi, English, or mixed. "
        "Output ONLY valid JSON. Never guess. Use null if absent."
    )

    user = (
        "From the case text below, extract:\n"
        "1. Metadata fields\n"
        "2. Tagged text sections\n\n"
        "Output this exact JSON:\n"
        "{\n"
        '  "metadata": {\n'
        '    "fir_number": null,\n'
        '    "police_station": null,\n'
        '    "district": null,\n'
        '    "date_of_incident": null,\n'
        '    "date_of_registration": null,\n'
        '    "chargesheet_date": null,\n'
        '    "sections_invoked": [],\n'
        '    "io_name": null,\n'
        '    "io_rank": null,\n'
        '    "accused_names": [],\n'
        '    "victim_name": null,\n'
        '    "victim_age": null,\n'
        '    "victim_gender": null,\n'
        '    "witness_count": 0\n'
        "  },\n"
        '  "sections": [\n'
        '    {"section_type": "fir|arrest|seizure|witness|evidence|scene|medical|general",\n'
        '     "text": "relevant text from document",\n'
        '     "confidence": 0.0-1.0}\n'
        "  ]\n"
        "}\n\n"
        f"TEXT:\n\"\"\"\n{text}\n\"\"\""
    )

    raw  = _call(system, user)
    data = _parse(raw)

    if not data:
        log_action("structure","WARN","Empty response from DeepSeek")
        return {"metadata": CaseMetadata(), "sections": [], "crime_type": "unknown"}

    # Build metadata
    m    = data.get("metadata", {})
    m    = _fallback_metadata(clean_text, m)
    age  = m.get("victim_age")
    try: age = int(age) if age else None
    except: age = None

    accused = m.get("accused_names") or []
    metadata = CaseMetadata(
        fir_number=m.get("fir_number"),
        police_station=m.get("police_station"),
        district=m.get("district"),
        date_of_incident=m.get("date_of_incident"),
        date_of_registration=m.get("date_of_registration"),
        chargesheet_date=m.get("chargesheet_date"),
        sections_invoked=m.get("sections_invoked") or [],
        io_name=m.get("io_name"),
        io_rank=m.get("io_rank"),
        accused_names=accused,
        accused_count=len(accused),
        victim_name=m.get("victim_name"),
        victim_age=age,
        victim_gender=m.get("victim_gender"),
        is_minor_victim=(age is not None and age < 18),
        witness_count=int(m.get("witness_count") or 0),
    )

    # Build tagged sections
    sections: list[TaggedSection] = []
    from config import SECTION_CONFIDENCE_MIN
    for s in data.get("sections", []):
        stype = s.get("section_type","general")
        if stype not in SECTION_TYPES: stype = "general"
        conf  = float(s.get("confidence", 1.0))
        status = "OK" if conf >= SECTION_CONFIDENCE_MIN else "WEAK"
        sections.append(TaggedSection(
            section_type=stype,
            text=str(s.get("text",""))[:3000],
            confidence=conf,
            status=status,
        ))

    # Always add a "general" section with full clean text for fallback
    sections.append(TaggedSection(section_type="general", text=clean_text[:4000], confidence=1.0))

    # Detect crime type
    crime_type = _detect_crime(metadata.sections_invoked)
    if "pocso" in clean_text.upper() or "POCSO" in clean_text:
        crime_type = "pocso"
    if metadata.is_minor_victim and crime_type == "kidnapping":
        crime_type = "kidnapping_minor"
    metadata.crime_type = crime_type

    # Section flags
    section_flags = {}
    found_types = {s.section_type for s in sections}
    for st in SECTION_TYPES:
        if st == "general": continue
        if st not in found_types:
            section_flags[st] = "MISSING"
        else:
            weak = any(s.section_type==st and s.status=="WEAK" for s in sections)
            section_flags[st] = "WEAK" if weak else "OK"

    log_action("structure","OK",
               f"crime={crime_type} sections={len(sections)} station={metadata.police_station}")
    return {"metadata": metadata, "sections": sections,
            "section_flags": section_flags, "crime_type": crime_type}