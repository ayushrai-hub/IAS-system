"""
report_generator.py — Hindi PDF report generation for IAS system.
Generates structured PDF reports for SOP audits and Samiksha analysis.
Uses FPDF2 with Unicode Hindi font support. Graceful fallback.
"""
import os, logging
from pathlib import Path
from datetime import datetime
from typing import Optional

from .config import (
    IAS_DIGITAL_SIGNATURE_PATH,
    IAS_LETTER_PDF_ENGINE,
    IAS_ORGANIZATION_LABEL,
    IAS_SIGNING_OFFICER_DESIGNATION,
    IAS_SIGNING_OFFICER_NAME,
)

try:
    from .html_letter_pdf import signature_to_data_uri
except ImportError:
    signature_to_data_uri = None  # type: ignore[misc,assignment]

logger = logging.getLogger(__name__)

_HAS_FPDF2 = False
try:
    from fpdf import FPDF
    _HAS_FPDF2 = True
except ImportError:
    pass

_HINDI_FONTS = [
    Path(__file__).parent / "fonts" / "NotoSansDevanagari-Regular.ttf",
    Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf"),
    Path("/Library/Fonts/Arial Unicode.ttf"),
]

_FONT_FOUND = None
_FONT_BOLD_FOUND = None


def _find_hindi_font() -> tuple:
    global _FONT_FOUND, _FONT_BOLD_FOUND
    if _FONT_FOUND:
        return _FONT_FOUND, _FONT_BOLD_FOUND
    for fp in _HINDI_FONTS:
        if fp.exists():
            _FONT_FOUND = str(fp)
            bold_path = str(fp).replace("-Regular", "-Bold").replace(".ttf", "Bold.ttf")
            _FONT_BOLD_FOUND = bold_path if Path(bold_path).exists() else _FONT_FOUND
            return _FONT_FOUND, _FONT_BOLD_FOUND
    _FONT_FOUND = "dejavu"
    _FONT_BOLD_FOUND = "dejavu"
    return _FONT_FOUND, _FONT_BOLD_FOUND


def _ensure_dir(path: str) -> Path:
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


class HindiPDF(FPDF):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.hindi_font, self.hindi_font_bold = _find_hindi_font()
        self._font_loaded = False
        self._load_hindi_font()

    def _load_hindi_font(self):
        try:
            if self.hindi_font and self.hindi_font != "dejavu":
                self.add_font("Hindi", "", self.hindi_font, uni=True)
                self.add_font("Hindi", "B", self.hindi_font_bold, uni=True)
                self._font_loaded = True
        except Exception as e:
            logger.warning(f"Hindi font load failed: {e}")
            self._font_loaded = False

    def hindi_cell(self, w, h=0, txt="", border=0, ln=0, align="L", fill=False,
                   bold=False, size=10):
        if self._font_loaded:
            self.set_font("Hindi", "B" if bold else "", size)
        else:
            self.set_font("Helvetica", "B" if bold else "", size)
        self.cell(w, h, txt, border, ln, align, fill)

    def hindi_multi_cell(self, w, h=5, txt="", border=0, align="L", fill=False,
                         bold=False, size=10):
        if self._font_loaded:
            self.set_font("Hindi", "B" if bold else "", size)
        else:
            self.set_font("Helvetica", "B" if bold else "", size)
        self.multi_cell(w, h, txt, border, align, fill)

    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.cell(0, 10, f"Page {self.page_no()}/{{nb}}", 0, 0, "C")


def generate_audit_report_pdf(report_data: dict, output_dir: str = "storage/reports",
                               filename: Optional[str] = None) -> str:
    """Generate Hindi PDF report for SOP Compliance Audit."""
    if not _HAS_FPDF2:
        logger.error("FPDF2 not installed")
        return ""
    _ensure_dir(output_dir)
    if not filename:
        case_id = report_data.get("case_id", "unknown")
        filename = f"audit_report_{case_id}_{datetime.now():%Y%m%d_%H%M%S}.pdf"

    pdf = HindiPDF()
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=20)
    meta = report_data.get("metadata", {})

    pdf.add_page()
    pdf.ln(40)
    pdf.set_font("Helvetica", "B", 24)
    pdf.cell(0, 15, "IAS - Intelligent Audit System", 0, 1, "C")
    pdf.set_font("Helvetica", "", 14)
    pdf.cell(0, 10, "SOP Compliance Audit Report", 0, 1, "C")
    pdf.ln(10)
    pdf.hindi_cell(0, 12, "एसओपी अनुपालन ऑडिट रिपोर्ट", ln=1, align="C", bold=True, size=16)
    pdf.ln(10)
    pdf.hindi_cell(0, 8, f"Case ID: {report_data.get('case_id', 'N/A')}", ln=1, size=11)
    pdf.hindi_cell(0, 8, f"FIR: {meta.get('fir_number', 'N/A')}", ln=1, size=11)
    pdf.hindi_cell(0, 8, f"PS: {meta.get('police_station', 'N/A')}", ln=1, size=11)
    pdf.hindi_cell(0, 8, f"District: {meta.get('district', 'N/A')}", ln=1, size=11)
    pdf.hindi_cell(0, 8, f"Crime: {meta.get('crime_type', 'N/A')}", ln=1, size=11)

    pdf.add_page()
    pdf.hindi_cell(0, 12, "Score Summary | स्कोर सारांश", ln=1, bold=True, size=14)
    compliance = report_data.get("compliance_score", 0)
    confidence = report_data.get("confidence_score", 0)
    risk = report_data.get("risk", "UNKNOWN")
    risk_color = (0, 180, 0) if risk == "GREEN" else (255, 180, 0) if risk == "YELLOW" else (200, 0, 0)
    pdf.set_text_color(*risk_color)
    pdf.hindi_cell(0, 10, f"Compliance: {compliance}%", ln=1, bold=True, size=14)
    pdf.hindi_cell(0, 10, f"Confidence: {confidence}%", ln=1, size=12)
    pdf.hindi_cell(0, 10, f"Risk: {risk}", ln=1, size=12)
    pdf.set_text_color(0, 0, 0)
    pdf.ln(5)
    pdf.hindi_cell(0, 8, f"Total Checks: {report_data.get('total_checks', 0)}", ln=1, size=11)
    pdf.set_text_color(0, 150, 0)
    pdf.hindi_cell(0, 8, f"Passed: {report_data.get('passed', 0)}", ln=1, size=11)
    pdf.set_text_color(200, 0, 0)
    pdf.hindi_cell(0, 8, f"Failed: {report_data.get('failed', 0)}", ln=1, size=11)
    pdf.set_text_color(0, 0, 0)

    results = report_data.get("results", [])
    if results:
        pdf.add_page()
        pdf.hindi_cell(0, 12, "Detailed Results | विस्तृत परिणाम", ln=1, bold=True, size=14)
        for r in results:
            outcome = r.get("outcome", "")
            if outcome == "FAIL":
                pdf.set_fill_color(255, 230, 230)
                pdf.set_text_color(180, 0, 0)
            elif outcome == "PASS":
                pdf.set_fill_color(230, 255, 230)
                pdf.set_text_color(0, 120, 0)
            else:
                pdf.set_fill_color(255, 245, 220)
                pdf.set_text_color(150, 100, 0)
            title = r.get("title_hi", r.get("title_en", ""))
            pdf.hindi_cell(0, 8, f"[{r.get('check_id', '?')}] {title} [{outcome}]",
                          ln=1, bold=True, size=10, fill=True)
            pdf.set_text_color(0, 0, 0)
            reason = r.get("reason_hi", "")
            if reason:
                pdf.hindi_cell(0, 6, f"Reason: {reason[:200]}", ln=1, size=9)
            pdf.ln(3)

    pdf.ln(10)
    pdf.set_font("Helvetica", "I", 8)
    pdf.cell(0, 8, "Auto-generated by IAS", 0, 1, "C")
    output_path = os.path.join(output_dir, filename)
    pdf.output(output_path)
    return output_path


def _truncate(txt: str, max_len: int) -> str:
    if not txt:
        return ""
    s = txt.strip().replace("\r", "")
    return s if len(s) <= max_len else s[: max_len - 1] + "…"


def prepare_official_letter_bundle(
    report_data: dict,
    letter: dict,
    signing: Optional[dict],
    include_check_ids: Optional[list],
    signature_image_path: Optional[str],
) -> Optional[dict]:
    """Shared payload for HTML + FPDF official letters. Returns None if invalid."""
    ids = [str(x).strip() for x in (include_check_ids or []) if str(x).strip()]
    if not ids:
        logger.warning("official letter: empty include_check_ids")
        return None

    results_all = report_data.get("results") or []
    by_id = {str(r.get("check_id")): r for r in results_all if r.get("check_id")}
    picked = []
    for cid in ids:
        row = by_id.get(cid)
        if row:
            picked.append(row)
    if not picked:
        logger.warning("official letter: no matching results for given ids")
        return None

    sign = signing or {}
    off_name = (sign.get("name") or IAS_SIGNING_OFFICER_NAME or "").strip()
    off_desig = (sign.get("designation") or IAS_SIGNING_OFFICER_DESIGNATION or "").strip()
    sig_path = (signature_image_path or IAS_DIGITAL_SIGNATURE_PATH or "").strip()

    meta = report_data.get("metadata") or {}
    fir = meta.get("fir_number") or "अज्ञात"
    ps_case = meta.get("police_station") or ""
    dist_case = meta.get("district") or ""

    letter = letter or {}
    to_station = (letter.get("recipient_station") or "").strip()
    to_officer = (letter.get("recipient_officer") or "").strip()
    contact = (letter.get("contact_note") or "").strip()
    dist_rng = (letter.get("district_range") or "").strip()
    remarks = (letter.get("remarks") or "").strip()

    line_to = to_station or ps_case or "—"
    dist_line = _truncate(dist_rng or dist_case, 180) if (dist_rng or dist_case) else ""
    subject = (
        f"विषय: FIR / संदर्भ क्र. {_truncate(str(fir), 60)} — "
        "SOP अनुपालन में पाई गई कमियों के सुधार व जांच गुणवत्ता सुनिश्चित करने हेतु।"
    )
    intro = (
        "निम्नलिखित बिंदु Intelligent Audit System (IAS) द्वारा दस्तावेज़ विश्लेषण व "
        "वैकल्पिक AI द्वितीय समीक्षा के उपरांत चिह्नित किए गए हैं। "
        "संबंधित इकाई इन्हें तत्काल दुरुस्त करे तथा आवश्यक होने पर वरिष्ठ कार्यालय को अवगत कराए। "
        "यह संदेश आंतरिक पर्यवेक्षण हेतु है; न्यायिक या अनुशासनिक निष्कर्ष स्वतः उत्पन्न नहीं होते।"
    )

    points = []
    for i, r in enumerate(picked, 1):
        title = r.get("title_hi") or r.get("title_en") or "—"
        reason = r.get("reason_hi") or ""
        outcome = r.get("outcome") or ""
        sopn = r.get("sop_number")
        ai_ok = bool(r.get("ai_reviewed") in (True, 1, "1"))
        ev = r.get("evidence_snippet") or ""
        points.append(
            {
                "idx": i,
                "sop_n": sopn,
                "title": _truncate(title, 400),
                "outcome": outcome,
                "ai_badge": ai_ok,
                "reason": _truncate(reason, 900) if reason else "",
                "evidence": _truncate(ev, 400) if ev else "",
            }
        )

    sig_uri = None
    if signature_to_data_uri:
        sig_uri = signature_to_data_uri(sig_path) if sig_path else None

    return {
        "org_label": _truncate(IAS_ORGANIZATION_LABEL, 200),
        "date_str": datetime.now().strftime("%d-%m-%Y"),
        "fir": fir,
        "line_to": _truncate(line_to, 180),
        "dist_line": dist_line,
        "to_officer": _truncate(to_officer, 160) if to_officer else "",
        "contact": _truncate(contact, 160) if contact else "",
        "subject": subject,
        "intro": intro,
        "remarks": _truncate(remarks, 1200) if remarks else "",
        "points": points,
        "off_name": _truncate(off_name, 120),
        "off_desig": _truncate(off_desig, 160),
        "sig_data_uri": sig_uri,
        "footer_note": "IAS — auto-generated supervisory memo",
        "samiksha_mode": False,
        "judgment_lines": [],
        "_picked": picked,
        "_sig_path_file": sig_path,
    }


def prepare_samiksha_official_letter_bundle(
    sam_row: dict,
    letter: dict,
    signing: Optional[dict],
    include_failure_ids: Optional[list],
    signature_image_path: Optional[str],
) -> Optional[dict]:
    """Payload for Samiksha supervisory PDF — selected DB failure row ids only."""
    raw_ids = include_failure_ids or []
    ids: list[int] = []
    for x in raw_ids:
        try:
            ids.append(int(x))
        except (TypeError, ValueError):
            continue
    if not ids:
        logger.warning("samiksha official letter: empty include_failure_ids")
        return None

    failures_all = sam_row.get("failures") or []
    by_id = {}
    for f in failures_all:
        fid = f.get("id")
        if fid is not None:
            by_id[int(fid)] = f

    picked = []
    for fid in ids:
        row = by_id.get(fid)
        if row:
            picked.append(row)
    if not picked:
        logger.warning("samiksha official letter: no matching failure rows")
        return None

    sign = signing or {}
    off_name = (sign.get("name") or IAS_SIGNING_OFFICER_NAME or "").strip()
    off_desig = (sign.get("designation") or IAS_SIGNING_OFFICER_DESIGNATION or "").strip()
    sig_path = (signature_image_path or IAS_DIGITAL_SIGNATURE_PATH or "").strip()

    letter = letter or {}
    to_station = (letter.get("recipient_station") or "").strip()
    to_officer = (letter.get("recipient_officer") or "").strip()
    contact = (letter.get("contact_note") or "").strip()
    dist_rng = (letter.get("district_range") or "").strip()
    remarks = (letter.get("remarks") or "").strip()

    fir = sam_row.get("fir_number") or "अज्ञात"
    ps_case = sam_row.get("police_station") or ""
    dist_case = sam_row.get("district") or ""

    line_to = to_station or ps_case or "—"
    dist_line = _truncate(dist_rng or dist_case, 180) if (dist_rng or dist_case) else ""

    case_ref = _truncate(str(sam_row.get("case_id_court") or "—"), 140)
    subject = (
        f"विषय: न्यायालय निर्णय संदर्भ {case_ref} — "
        "अनुसंधान / साक्ष्य / अभियोजन में न्यायालय द्वारा चिह्नित कमियों के सुधार हेतु।"
    )
    intro = (
        "निम्नलिखित बिंदु न्यायालय के निर्णय पाठ से Intelligent Audit System (IAS) द्वारा "
        "संरचित किए गए हैं। संबंधित इकाई सही एसओपी व कार्यविधि के अनुसार तत्काल सुधार करे तथा "
        "आवश्यक होने पर वरिष्ठ कार्यालय को अवगत कराए। सम्मानित संबोधन का प्रयोग नहीं — "
        "यह आंतरिक पर्यवेक्षण संदेश है।"
    )

    court_name = (sam_row.get("court_name") or "").strip()
    jdate = (sam_row.get("judgment_date") or "").strip()
    accused = (sam_row.get("accused_name") or "").strip()
    cnr = (sam_row.get("cnr") or "").strip()

    judgment_lines = [
        f"न्यायालय मामला / क्रमांक: {sam_row.get('case_id_court') or '—'}",
    ]
    if cnr:
        judgment_lines.append(f"CNR: {cnr}")
    if court_name:
        judgment_lines.append(f"न्यायालय: {court_name}")
    if jdate:
        judgment_lines.append(f"निर्णय दिनांक: {jdate}")
    if accused:
        judgment_lines.append(f"अभियुक्त: {accused}")
    judgment_lines.append(f"FIR / थाना / जिला: {fir} / {ps_case or '—'} / {dist_case or '—'}")

    points = []
    for i, r in enumerate(picked, 1):
        title = r.get("title_hi") or r.get("title_en") or "—"
        reason = r.get("description_hi") or ""
        hint = (r.get("court_quote_hint") or "").strip()
        pref = (r.get("court_paragraph_ref") or "").strip()
        ev = " — ".join(x for x in (hint, pref) if x)
        sug = (r.get("suggestion_hi") or "").strip()
        if sug:
            reason = (reason + "\nसुझित कार्रवाई: " + sug).strip()
        cat = (r.get("category") or "").strip()
        points.append(
            {
                "idx": i,
                "samiksha_mode": True,
                "code": str(r.get("code") or "—"),
                "category": cat,
                "title": _truncate(title, 400),
                "outcome": "FAIL",
                "ai_badge": False,
                "reason": _truncate(reason, 950) if reason else "",
                "evidence": _truncate(ev, 420) if ev else "",
                "sop_n": "",
            }
        )

    sig_uri = None
    if signature_to_data_uri:
        sig_uri = signature_to_data_uri(sig_path) if sig_path else None

    return {
        "org_label": _truncate(IAS_ORGANIZATION_LABEL, 200),
        "date_str": datetime.now().strftime("%d-%m-%Y"),
        "fir": fir,
        "line_to": _truncate(line_to, 180),
        "dist_line": dist_line,
        "to_officer": _truncate(to_officer, 160) if to_officer else "",
        "contact": _truncate(contact, 160) if contact else "",
        "subject": subject,
        "intro": intro,
        "remarks": _truncate(remarks, 1200) if remarks else "",
        "points": points,
        "off_name": _truncate(off_name, 120),
        "off_desig": _truncate(off_desig, 160),
        "sig_data_uri": sig_uri,
        "footer_note": "IAS — Samiksha supervisory memo (court-identified failures)",
        "samiksha_mode": True,
        "judgment_lines": judgment_lines,
        "_picked": picked,
        "_sig_path_file": sig_path,
    }


def _official_letter_fpdf_write(prep: dict, output_path: str) -> None:
    """Legacy FPDF path using prepared bundle."""
    pdf = HindiPDF()
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()

    pdf.hindi_cell(0, 10, prep["org_label"], ln=1, bold=True, size=12)
    pdf.ln(2)
    pdf.hindi_cell(0, 9, f"दिनांक: {prep['date_str']}", ln=1, size=10)
    pdf.ln(4)

    pdf.hindi_cell(0, 10, "प्रेषणार्थी (पुलिस इकाई)", ln=1, bold=True, size=11)
    pdf.hindi_cell(0, 8, f"थाना / इकाई: {prep['line_to']}", ln=1, size=10)
    if prep["dist_line"]:
        pdf.hindi_cell(0, 8, f"जिला / रेंज: {prep['dist_line']}", ln=1, size=10)
    if prep["to_officer"]:
        pdf.hindi_cell(
            0,
            8,
            f"संबंधित अधिकारी (IO / SHO): {prep['to_officer']}",
            ln=1,
            size=10,
        )
    if prep["contact"]:
        pdf.hindi_cell(0, 8, f"संपर्क संदर्भ: {prep['contact']}", ln=1, size=10)

    pdf.ln(3)
    pdf.hindi_multi_cell(0, 6, prep["subject"], bold=True, size=11)
    pdf.ln(2)
    pdf.hindi_multi_cell(0, 6, prep["intro"], size=10)
    pdf.ln(2)
    if prep["remarks"]:
        pdf.hindi_cell(0, 8, "टिप्पणी (पर्यवेक्षक):", ln=1, bold=True, size=10)
        pdf.hindi_multi_cell(0, 6, prep["remarks"], size=10)
        pdf.ln(2)

    pdf.hindi_cell(0, 10, "चिह्नित बिंदु (चयनित)", ln=1, bold=True, size=11)
    pdf.ln(1)

    for p in prep["points"]:
        if prep.get("samiksha_mode"):
            cat = (p.get("category") or "").strip()
            cc = (p.get("code") or "").strip()
            tail = f" — {cat}" if cat else ""
            head = f"{p['idx']}. [{cc}]{tail} {p['title']} — {p['outcome']}"
        else:
            head = f"{p['idx']}. [SOP-{p['sop_n']}] {p['title']} — {p['outcome']}"
            if p["ai_badge"]:
                head += " (AI द्वितीय समीक्षा)"
        pdf.hindi_multi_cell(0, 6, head, bold=True, size=10)
        if p["reason"]:
            pdf.hindi_multi_cell(0, 5, p["reason"], size=9)
        if p["evidence"]:
            pdf.set_text_color(0, 70, 130)
            pdf.hindi_multi_cell(0, 5, f"साक्ष्य अंश: {p['evidence']}", size=8)
            pdf.set_text_color(0, 0, 0)
        pdf.ln(2)

    pdf.ln(6)
    pdf.hindi_cell(0, 8, "हस्ताक्षर:", ln=1, bold=True, size=10)

    sig_path = prep.get("_sig_path_file") or ""
    img_ok = False
    if sig_path:
        sp = Path(sig_path)
        if sp.is_file():
            try:
                pdf.image(str(sp), x=pdf.get_x(), y=pdf.get_y(), w=42)
                pdf.ln(22)
                img_ok = True
            except Exception as e:
                logger.warning(f"Signature image embed failed: {e}")

    if prep["off_name"]:
        pdf.hindi_cell(0, 8, prep["off_name"], ln=1, bold=True, size=11)
    if prep["off_desig"]:
        pdf.hindi_cell(0, 7, prep["off_desig"], ln=1, size=10)

    if not img_ok and sig_path:
        pdf.set_font("Helvetica", "I", 8)
        pdf.cell(0, 6, "(हस्ताक्षर छवि लोड नहीं हो सकी — पथ जाँचें)", 0, 1)

    pdf.ln(4)
    pdf.set_font("Helvetica", "I", 8)
    pdf.cell(0, 6, prep.get("footer_note") or "IAS — auto-generated supervisory memo", 0, 1, "C")

    pdf.output(output_path)


def generate_samiksha_official_letter_pdf(
    sam_row: dict,
    letter: dict,
    signing: Optional[dict] = None,
    include_failure_ids: Optional[list] = None,
    output_dir: str = "storage/reports",
    filename: Optional[str] = None,
    signature_image_path: Optional[str] = None,
) -> str:
    prep = prepare_samiksha_official_letter_bundle(
        sam_row, letter, signing, include_failure_ids, signature_image_path
    )
    if prep is None:
        return ""

    _ensure_dir(output_dir)
    sid = sam_row.get("id", "x")
    if not filename:
        filename = f"samiksha_official_letter_{sid}_{datetime.now():%Y%m%d_%H%M%S}.pdf"

    engine = (IAS_LETTER_PDF_ENGINE or "auto").strip().lower()

    if engine in ("auto", "html"):
        try:
            from .html_letter_pdf import write_official_letter_playwright_pdf

            tmpl_prep = {k: v for k, v in prep.items() if not k.startswith("_")}
            html_path = write_official_letter_playwright_pdf(tmpl_prep, output_dir, filename)
            if html_path:
                return html_path
        except Exception as e:
            logger.warning("Samiksha HTML letter PDF failed: %s", e)
        if engine == "html":
            logger.error("IAS_LETTER_PDF_ENGINE=html but Playwright PDF failed")
            return ""

    if not _HAS_FPDF2:
        logger.error("FPDF2 not installed")
        return ""

    output_path = os.path.join(output_dir, filename)
    _official_letter_fpdf_write(prep, output_path)
    return output_path


def generate_audit_official_letter_pdf(
    report_data: dict,
    letter: dict,
    signing: Optional[dict] = None,
    include_check_ids: Optional[list] = None,
    output_dir: str = "storage/reports",
    filename: Optional[str] = None,
    signature_image_path: Optional[str] = None,
) -> str:
    """
    Supervisory warning-style memo in Hindi: no honorifics for addressees.
    Only ``include_check_ids`` rows are embedded (preserves supervisor selection).

    Engine: ``IAS_LETTER_PDF_ENGINE`` = ``auto`` (try HTML/Playwright then FPDF),
    ``html``, or ``fpdf``.
    """
    prep = prepare_official_letter_bundle(
        report_data, letter, signing, include_check_ids, signature_image_path
    )
    if prep is None:
        return ""

    _ensure_dir(output_dir)
    if not filename:
        cid = report_data.get("case_id", "x")
        filename = f"audit_official_letter_{cid}_{datetime.now():%Y%m%d_%H%M%S}.pdf"

    engine = (IAS_LETTER_PDF_ENGINE or "auto").strip().lower()

    if engine in ("auto", "html"):
        try:
            from .html_letter_pdf import write_official_letter_playwright_pdf

            tmpl_prep = {k: v for k, v in prep.items() if not k.startswith("_")}
            html_path = write_official_letter_playwright_pdf(tmpl_prep, output_dir, filename)
            if html_path:
                return html_path
        except Exception as e:
            logger.warning("HTML letter PDF path failed: %s", e)
        if engine == "html":
            logger.error("IAS_LETTER_PDF_ENGINE=html but Playwright PDF failed — install playwright + chromium")
            return ""

    if not _HAS_FPDF2:
        logger.error("FPDF2 not installed")
        return ""

    output_path = os.path.join(output_dir, filename)
    _official_letter_fpdf_write(prep, output_path)
    return output_path


def generate_samiksha_report_pdf(report_data: dict, output_dir: str = "storage/reports",
                                  filename: Optional[str] = None) -> str:
    """Generate Hindi PDF for Samiksha (Judgment Analysis) Report."""
    if not _HAS_FPDF2:
        logger.error("FPDF2 not installed")
        return ""
    _ensure_dir(output_dir)
    if not filename:
        filename = f"samiksha_report_{datetime.now():%Y%m%d_%H%M%S}.pdf"

    pdf = HindiPDF()
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=20)

    pdf.add_page()
    pdf.ln(40)
    pdf.set_font("Helvetica", "B", 24)
    pdf.cell(0, 15, "IAS - Intelligent Audit System", 0, 1, "C")
    pdf.set_font("Helvetica", "", 14)
    pdf.cell(0, 10, "Samiksha - Court Judgment Analysis", 0, 1, "C")
    pdf.ln(10)
    pdf.hindi_cell(0, 12, "समीक्षा - न्यायालय निर्णय विश्लेषण", ln=1, align="C", bold=True, size=16)
    pdf.ln(10)
    pdf.hindi_cell(0, 8, f"Court case: {report_data.get('case_id_court', 'N/A')}", ln=1, size=11)
    if report_data.get("cnr"):
        pdf.hindi_cell(0, 8, f"CNR: {report_data.get('cnr')}", ln=1, size=11)
    if report_data.get("court_name"):
        pdf.hindi_cell(0, 8, f"Court: {report_data.get('court_name')}", ln=1, size=11)
    if report_data.get("judge_name"):
        pdf.hindi_cell(0, 8, f"Judge: {report_data.get('judge_name')}", ln=1, size=11)
    pdf.hindi_cell(0, 8, f"FIR: {report_data.get('fir_number', 'N/A')}", ln=1, size=11)
    pdf.hindi_cell(0, 8, f"PS: {report_data.get('police_station', 'N/A')}", ln=1, size=11)
    pdf.hindi_cell(0, 8, f"District: {report_data.get('district', 'N/A')}", ln=1, size=11)
    if report_data.get("accused_name"):
        pdf.hindi_cell(0, 8, f"Accused: {report_data.get('accused_name')}", ln=1, size=11)
    if report_data.get("judgment_date"):
        pdf.hindi_cell(0, 8, f"Decision date: {report_data.get('judgment_date')}", ln=1, size=11)
    rb = report_data.get("risk_band") or ""
    if rb:
        pdf.hindi_cell(0, 8, f"Risk band: {rb}", ln=1, size=11)
    pdf.ln(5)

    verdict = report_data.get("verdict", "unknown")
    if verdict == "acquittal":
        pdf.set_text_color(200, 0, 0)
        pdf.hindi_cell(0, 12, "Verdict: ACQUITTAL / बरी", ln=1, bold=True, size=14)
    elif verdict == "conviction":
        pdf.set_text_color(0, 120, 0)
        pdf.hindi_cell(0, 12, "Verdict: CONVICTION / दोषसिद्धि", ln=1, bold=True, size=14)
    else:
        pdf.hindi_cell(0, 12, f"Verdict: {verdict}", ln=1, size=12)
    pdf.set_text_color(0, 0, 0)

    ocr_warning = report_data.get("ocr_warning", "")
    if ocr_warning:
        pdf.set_text_color(200, 100, 0)
        pdf.hindi_cell(0, 8, f"WARNING: {ocr_warning}", ln=1, size=10)
        pdf.set_text_color(0, 0, 0)

    failures = report_data.get("failures", [])
    pdf.add_page()
    pdf.hindi_cell(0, 12, "Investigation Failures | पाई गई कमियां", ln=1, bold=True, size=14)
    pdf.hindi_cell(0, 8, f"Total: {len(failures)}", ln=1, size=11)
    if not failures:
        pdf.hindi_cell(0, 10, "No significant failures identified.", ln=1, size=11)
    else:
        for i, f in enumerate(failures, 1):
            sev = f.get("severity", "")
            if sev == "critical":
                pdf.set_fill_color(255, 220, 220)
                pdf.set_text_color(180, 0, 0)
            elif sev == "major":
                pdf.set_fill_color(255, 240, 200)
                pdf.set_text_color(150, 80, 0)
            else:
                pdf.set_fill_color(240, 240, 240)
                pdf.set_text_color(80, 80, 80)
            cat = (f.get("category") or "").strip()
            title = f.get("title_hi", "")
            head = f"{i}. [{f.get('code', '?')}]"
            if cat:
                head += f" ({cat})"
            head += f" [{sev.upper()}] — {title[:180]}"
            pdf.hindi_cell(0, 8, head, ln=1, bold=True, size=10, fill=True)
            pdf.set_text_color(0, 0, 0)
            ten = (f.get("title_en") or "").strip()
            if ten:
                pdf.set_text_color(60, 60, 60)
                pdf.hindi_multi_cell(0, 5, f"EN: {ten[:800]}", size=8)
                pdf.set_text_color(0, 0, 0)
            desc = (f.get("description_hi") or "").strip()
            if desc:
                pdf.hindi_multi_cell(0, 6, desc[:2000], size=9)
            pref = (f.get("court_paragraph_ref") or "").strip()
            hint = (f.get("court_quote_hint") or "").strip()
            anchor = " — ".join(x for x in (hint, pref) if x)
            if anchor:
                pdf.set_text_color(0, 60, 120)
                pdf.hindi_multi_cell(0, 5, f"अंश / संदर्भ: {anchor[:500]}", size=8)
                pdf.set_text_color(0, 0, 0)
            cs = (f.get("court_statement") or "").strip()
            if cs and cs != anchor:
                pdf.set_text_color(0, 60, 120)
                pdf.hindi_multi_cell(0, 5, f"Court note: {cs[:400]}", size=8)
                pdf.set_text_color(0, 0, 0)
            actor = (f.get("responsible_actor") or "").strip()
            if actor:
                pdf.hindi_cell(0, 6, f"Responsible: {actor}", ln=1, size=8)
            sug = (f.get("suggestion_hi") or "").strip()
            if sug:
                pdf.set_text_color(0, 90, 40)
                pdf.hindi_multi_cell(0, 5, f"SOP / remediation: {sug[:600]}", size=8)
                pdf.set_text_color(0, 0, 0)
            pdf.ln(4)

    draft = report_data.get("draft_mail_hi", "")
    if draft:
        pdf.add_page()
        pdf.hindi_cell(0, 12, "Draft Notice | प्रारूप पत्र", ln=1, bold=True, size=14)
        pdf.hindi_multi_cell(0, 6, draft, size=10)

    pdf.ln(10)
    pdf.set_font("Helvetica", "I", 8)
    pdf.cell(0, 8, "Auto-generated by IAS", 0, 1, "C")
    output_path = os.path.join(output_dir, filename)
    pdf.output(output_path)
    return output_path