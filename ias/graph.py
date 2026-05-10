"""
graph.py — LangGraph orchestration tying all nodes.
Nodes return dicts. State merges automatically.
"""
from datetime import datetime
from langgraph.graph import StateGraph, END
from .config import OCR_CONFIDENCE_MIN
from .models import GraphState, CaseMetadata, AuditReport, TaggedSection
from .db import save_case, save_results, update_case_score, log_action
from . import ocr, structure, sop_engine, ai_pass, report
from .report_pdf import generate_audit_pdf

def node_ocr(state:GraphState) -> dict:
    result = ocr.run_ocr(state.file_path, original_filename=state.original_filename, audit_folder=state.audit_folder)
    quality_metrics = result.get("quality_metrics")
    if quality_metrics and isinstance(quality_metrics, dict):
        from .models import OCRQualityMetrics
        quality_metrics_obj = OCRQualityMetrics(**quality_metrics)
    else:
        quality_metrics_obj = None
    
    return {
        "raw_text":          result["raw_text"],
        "clean_text":        result["clean_text"],
        "ocr_used":          result["ocr_used"],
        "ocr_quality_ok":    result.get("quality_ok", False),
        "ocr_quality_metrics": quality_metrics_obj,
        "file_hash":         result["file_hash"],
        "stored_name":       result.get("stored_name", ""),
        "errors": state.errors + ([] if result.get("quality_ok", False) else
                  [f"OCR quality: {result.get('quality_reason', 'unknown')}"]),
    }

def node_structure(state:GraphState) -> dict:
    if not state.clean_text or len(state.clean_text) < 30:
        # Text too short - create minimal metadata and continue
        from .models import CaseMetadata
        return {"metadata": CaseMetadata(phase=state.phase, crime_type="unknown"),
                "sections": [TaggedSection(section_type="general", text=state.clean_text or "")],
                "section_flags": {}}
    try:
        result = structure.extract_structure(state.clean_text)
    except Exception as e:
        log_action("structure","ERROR",str(e))
        from .models import CaseMetadata
        return {"metadata": CaseMetadata(phase=state.phase, crime_type="unknown"),
                "sections": [TaggedSection(section_type="general", text=state.clean_text[:4000])],
                "section_flags": {}}
    meta = result["metadata"]
    meta.phase = state.phase
    if not meta.crime_type:
        meta.crime_type = "unknown"
    return {
        "metadata":      meta,
        "sections":      result["sections"],
        "section_flags": result.get("section_flags", {}),
    }

def node_sop(state:GraphState) -> dict:
    import json
    from pathlib import Path

    crime_type = "unknown"
    if state.metadata and state.metadata.crime_type:
        crime_type = state.metadata.crime_type
    try:
        results = sop_engine.run_sop_engine(
            crime_type=crime_type,
            phase=state.phase,
            sections=state.sections or [],
            section_flags=state.section_flags or {},
        )
    except Exception as e:
        log_action("sop","ERROR",str(e))
        results = []

    # 🔥 NEW: Persist SOP matches for audit trail
    if results:
        # Convert CheckResult objects to dicts for JSON serialization
        matches_data = [r.model_dump() if hasattr(r, 'model_dump') else r.__dict__ for r in results]

        # Save to audit folder if available
        if state.audit_folder:
            match_path = Path(state.audit_folder) / "sop_matches.json"
            with open(match_path, "w", encoding="utf-8") as f:
                json.dump(matches_data, f, ensure_ascii=False, indent=2)
        # Also save to global storage for backward compatibility
        elif state.file_hash:
            Path("storage/sop_matches").mkdir(parents=True, exist_ok=True)
            matches_file = f"storage/sop_matches/{state.file_hash}.json"
            with open(matches_file, "w", encoding="utf-8") as f:
                json.dump(matches_data, f, ensure_ascii=False, indent=2)

    return {"check_results": results}

def node_ai(state:GraphState) -> dict:
    try:
        updated = ai_pass.run_ai_pass(state.check_results, state.sections,
                                       fhash=state.file_hash,
                                       audit_folder=state.audit_folder)
    except Exception as e:
        log_action("ai_pass","ERROR",str(e))
        updated = state.check_results  # keep rule engine results if AI fails
    return {"check_results": updated}

def node_score(state:GraphState) -> dict:
    results  = state.check_results
    comp, conf, risk, stats = report.score(results)
    suggestions = report.generate_suggestions(results)
    insuff = stats.get("insufficient",0) >= max(2, len(results)//4) or not state.ocr_quality_ok
    crit_fails = [r.check_id for r in results if r.outcome=="FAIL" and r.severity=="critical"]

    meta = state.metadata or CaseMetadata(phase=state.phase)
    fname = state.file_path.split("/")[-1]
    case_id = save_case(meta, fname, state.file_hash)
    save_results(case_id, results)
    update_case_score(case_id, comp, conf, risk, insuff, state.ocr_used)
    log_action("score","OK",f"case={case_id} score={comp} risk={risk}", case_id)

    final = AuditReport(
        case_id=case_id,
        file_hash=state.file_hash,
        metadata=meta,
        section_flags=state.section_flags,
        results=results,
        total_checks=stats["total"],
        passed=stats["passed"],
        failed=stats["failed"],
        cannot_verify=stats["cannot_verify"],
        insufficient=stats["insufficient"],
        compliance_score=comp,
        confidence_score=conf,
        risk=risk,
        critical_failures=crit_fails,
        suggestions=suggestions,
        insufficient_flag=insuff,
        ocr_used=state.ocr_used,
        lang=state.lang,
    )

    # 🔥 NEW: Save final report to audit folder
    if state.audit_folder:
        import json
        from pathlib import Path
        report_path = Path(state.audit_folder) / "report.json"
        report_data = final.model_dump(mode="json")
        with open(report_path, "w", encoding="utf-8") as f:
            json.dump(report_data, f, ensure_ascii=False, indent=2)
        log_action("report","INFO",f"Report saved to {report_path}")

    # Generate PDF report
    try:
        if state.audit_folder:
            report_data = final.model_dump(mode="json")
            pdf_path = generate_audit_pdf(
                report_data,
                filename=f"audit_report_case_{case_id}.pdf"
            )
            if pdf_path:
                log_action("report", "INFO", f"PDF report: {pdf_path}")
    except Exception as e:
        log_action("report", "ERROR", f"PDF generation: {e}")

    return {"final_report": final}

def build_graph():
    g = StateGraph(GraphState)
    g.add_node("ocr",       node_ocr)
    g.add_node("structure", node_structure)
    g.add_node("sop",       node_sop)
    g.add_node("ai",        node_ai)
    g.add_node("score",     node_score)
    g.set_entry_point("ocr")
    g.add_edge("ocr","structure")
    g.add_edge("structure","sop")
    g.add_edge("sop","ai")
    g.add_edge("ai","score")
    g.add_edge("score",END)
    return g.compile()

_graph = None
def get_graph():
    global _graph
    if _graph is None: _graph = build_graph()
    return _graph

def run_audit(file_path:str, phase:str="chargesheet", lang:str="hi",
              original_filename:str="document.pdf",
              audit_folder:str="") -> AuditReport:
    log_action("pipeline","START",f"file={file_path} phase={phase}")
    initial = GraphState(file_path=file_path, phase=phase, lang=lang,
                         original_filename=original_filename,
                         audit_folder=audit_folder)
    result  = get_graph().invoke(initial)
    final   = GraphState(**result) if isinstance(result,dict) else result
    if not final.final_report:
        raise RuntimeError("Pipeline produced no report")
    return final.final_report