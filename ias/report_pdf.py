"""
report_pdf.py — Generate PDF reports from SamikshaReport and AuditReport models.
Supports Hindi Unicode text via reportlab.
"""
from datetime import datetime
from pathlib import Path
from typing import Optional
from .config import BASE_DIR
from .db import log_action

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm, cm
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False


def _register_hindi_font():
    """Attempt to register a Hindi Unicode font for PDF generation."""
    font_name = "Helvetica"
    if not REPORTLAB_AVAILABLE:
        return font_name
    try:
        font_paths = [
            "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
            "/Library/Fonts/Arial Unicode.ttf",
            "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
            str(Path.home() / ".fonts" / "NotoSansDevanagari-Regular.ttf"),
        ]
        for fp in font_paths:
            if Path(fp).exists():
                pdfmetrics.registerFont(TTFont("HindiFont", fp))
                font_name = "HindiFont"
                break
    except Exception as e:
        log_action("report_pdf", "WARN", f"Font registration: {e}")
    return font_name


def _make_styles(font_name: str):
    styles = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("HindiTitle", parent=styles["Heading1"], fontName=font_name, fontSize=16, leading=20, spaceAfter=12, alignment=1),
        "heading": ParagraphStyle("HindiHeading", parent=styles["Heading2"], fontName=font_name, fontSize=13, leading=16, spaceAfter=8, spaceBefore=12),
        "normal": ParagraphStyle("HindiNormal", parent=styles["Normal"], fontName=font_name, fontSize=10, leading=14, spaceAfter=6),
        "bold": ParagraphStyle("HindiBold", parent=styles["Normal"], fontName=font_name, fontSize=10, leading=14),
        "small": ParagraphStyle("HindiSmall", parent=styles["Normal"], fontName=font_name, fontSize=8, leading=10, spaceAfter=4, textColor=colors.grey),
    }


def generate_samiksha_pdf(report: dict, filename: Optional[str] = None) -> str:
    """Generate PDF for a Samiksha judgment analysis."""
    if not REPORTLAB_AVAILABLE:
        return ""
    if not filename:
        filename = f"samiksha_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    if not filename.endswith(".pdf"):
        filename += ".pdf"
    out_dir = BASE_DIR / "storage" / "reports"
    out_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = str(out_dir / filename)
    try:
        doc = SimpleDocTemplate(pdf_path, pagesize=A4, leftMargin=2*cm, rightMargin=2*cm, topMargin=2*cm, bottomMargin=2*cm)
        font_name = _register_hindi_font()
        s = _make_styles(font_name)
        elements = []
        elements.append(Paragraph("समीक्षा रिपोर्ट (Samiksha Report)", s["title"]))
        elements.append(Spacer(1, 6*mm))
        meta_fields = [
            ("केस संख्या", str(report.get("case_id_court", "N/A"))),
            ("FIR संख्या", str(report.get("fir_number", "N/A"))),
            ("थाना", str(report.get("police_station", "N/A"))),
            ("जिला", str(report.get("district", "N/A"))),
            ("IO नाम", str(report.get("io_name", "N/A"))),
            ("निर्णय", str(report.get("verdict", "N/A"))),
        ]
        meta_rows = [[Paragraph(f"<b>{k}</b>", s["bold"]), Paragraph(v, s["normal"])] for k, v in meta_fields]
        meta_table = Table(meta_rows, colWidths=[4*cm, 11*cm])
        meta_table.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey), ("PADDING", (0, 0), (-1, -1), 6)]))
        elements.append(meta_table)
        elements.append(Spacer(1, 6*mm))
        conf = report.get("confidence_score", 0.0)
        elements.append(Paragraph(f"विश्वास स्कोर: {conf:.1f}%", s["heading"]))
        failures = report.get("failures", [])
        if failures:
            elements.append(Paragraph("पाई गई कमियां", s["heading"]))
            for i, f in enumerate(failures, 1):
                code = f.get("code", "") if isinstance(f, dict) else f.code
                title = f.get("title_hi", "") if isinstance(f, dict) else f.title_hi
                severity = f.get("severity", "") if isinstance(f, dict) else f.severity
                sop_ids = f.get("mapped_sop_ids", []) if isinstance(f, dict) else f.mapped_sop_ids
                confirmed = f.get("ai_confirmed", False) if isinstance(f, dict) else f.ai_confirmed
                mark = "✓" if confirmed else "?"
                text = f"{i}. [{code}] {title} [{mark}] — {severity}"
                if sop_ids:
                    text += f" (SOP: {', '.join(str(s) for s in sop_ids)})"
                elements.append(Paragraph(text, s["normal"]))
        draft = report.get("draft_mail_hi", "")
        if draft:
            elements.append(Spacer(1, 6*mm))
            elements.append(Paragraph("प्रारूप पत्र", s["heading"]))
            for para in draft.split("\n"):
                if para.strip():
                    elements.append(Paragraph(para.strip(), s["normal"]))
        elements.append(Spacer(1, 15*mm))
        elements.append(Paragraph(f"रिपोर्ट तिथि: {report.get('generated_at', datetime.now().isoformat())}", s["small"]))
        doc.build(elements)
        return pdf_path
    except Exception as e:
        log_action("report_pdf", "ERROR", f"PDF failed: {e}")
        return ""


def generate_audit_pdf(report: dict, filename: Optional[str] = None) -> str:
    """Generate PDF for an AuditReport (SOP Checker)."""
    if not REPORTLAB_AVAILABLE:
        return ""
    if not filename:
        filename = f"audit_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    if not filename.endswith(".pdf"):
        filename += ".pdf"
    out_dir = BASE_DIR / "storage" / "reports"
    out_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = str(out_dir / filename)
    try:
        doc = SimpleDocTemplate(pdf_path, pagesize=A4, leftMargin=2*cm, rightMargin=2*cm, topMargin=2*cm, bottomMargin=2*cm)
        font_name = _register_hindi_font()
        s = _make_styles(font_name)
        elements = []
        elements.append(Paragraph("अनुपालन ऑडिट रिपोर्ट", s["title"]))
        elements.append(Spacer(1, 6*mm))
        meta = report.get("metadata", {})
        meta_fields = [
            ("FIR संख्या", str(meta.get("fir_number", "N/A"))),
            ("थाना", str(meta.get("police_station", "N/A"))),
            ("जिला", str(meta.get("district", "N/A"))),
            ("IO नाम", str(meta.get("io_name", "N/A"))),
            ("अपराध प्रकार", str(meta.get("crime_type", "N/A"))),
        ]
        meta_rows = [[Paragraph(f"<b>{k}</b>", s["bold"]), Paragraph(v, s["normal"])] for k, v in meta_fields]
        meta_table = Table(meta_rows, colWidths=[4*cm, 11*cm])
        meta_table.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey), ("PADDING", (0, 0), (-1, -1), 6)]))
        elements.append(meta_table)
        elements.append(Spacer(1, 6*mm))
        elements.append(Paragraph("स्कोर", s["heading"]))
        comp = report.get("compliance_score", 0.0)
        conf = report.get("confidence_score", 0.0)
        risk = report.get("risk", "UNKNOWN")
        total = report.get("total_checks", 0)
        passed = report.get("passed", 0)
        failed = report.get("failed", 0)
        score_rows = [
            [Paragraph("अनुपालन स्कोर", s["normal"]), Paragraph(f"<b>{comp:.1f}%</b>", s["bold"])],
            [Paragraph("विश्वास स्कोर", s["normal"]), Paragraph(f"<b>{conf:.1f}%</b>", s["bold"])],
            [Paragraph("जोखिम", s["normal"]), Paragraph(f"<b>{risk}</b>", s["bold"])],
            [Paragraph("पास/फेल", s["normal"]), Paragraph(f"{passed}/{failed}", s["normal"])],
            [Paragraph("कुल", s["normal"]), Paragraph(str(total), s["normal"])],
        ]
        score_table = Table(score_rows, colWidths=[6*cm, 9*cm])
        score_table.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey), ("PADDING", (0, 0), (-1, -1), 6)]))
        elements.append(score_table)
        elements.append(Spacer(1, 15*mm))
        elements.append(Paragraph(f"रिपोर्ट तिथि: {report.get('generated_at', datetime.now().isoformat())}", s["small"]))
        doc.build(elements)
        return pdf_path
    except Exception as e:
        log_action("report_pdf", "ERROR", f"PDF failed: {e}")
        return ""