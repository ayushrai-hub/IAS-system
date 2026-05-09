from typing import Optional, Literal
from datetime import datetime
from pydantic import BaseModel, Field
from sqlalchemy import Column, Integer, String, DateTime, Boolean
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()

class Audit(Base):
    __tablename__ = "audits"

    id = Column(Integer, primary_key=True, index=True)

    original_filename = Column(String)
    stored_filename = Column(String)

    audit_folder = Column(String)

    upload_time = Column(DateTime, default=datetime.utcnow)

    status = Column(String, default="processing")

    ocr_quality = Column(String, default="unknown")
    ocr_warning = Column(String, nullable=True)
    partial_analysis = Column(Boolean, default=False)

Outcome  = Literal["PASS","FAIL","CANNOT_VERIFY","INSUFFICIENT_DATA"]
Phase    = Literal["fir","chargesheet","both"]
Severity = Literal["critical","major","minor"]
SectionStatus = Literal["OK","WEAK","MISSING"]

class CaseMetadata(BaseModel):
    fir_number:           Optional[str] = None
    police_station:       Optional[str] = None
    district:             Optional[str] = None
    date_of_incident:     Optional[str] = None
    date_of_registration: Optional[str] = None
    chargesheet_date:     Optional[str] = None
    sections_invoked:     list[str]     = Field(default_factory=list)
    io_name:              Optional[str] = None
    io_rank:              Optional[str] = None
    accused_names:        list[str]     = Field(default_factory=list)
    accused_count:        int           = 0
    victim_name:          Optional[str] = None
    victim_age:           Optional[int] = None
    victim_gender:        Optional[str] = None
    is_minor_victim:      bool          = False
    witness_count:        int           = 0
    crime_type:           Optional[str] = None
    phase:                str           = "chargesheet"

class TaggedSection(BaseModel):
    section_type: str
    text:         str
    confidence:   float = 1.0
    status:       SectionStatus = "OK"

class CheckResult(BaseModel):
    check_id:         str
    sop_number:       int
    group:            str
    title_hi:         str
    title_en:         str
    severity:         Severity
    outcome:          Outcome
    reason_hi:        str
    evidence_snippet: Optional[str] = None
    ai_reviewed:      bool          = False
    court_locked:     bool          = False
    suggestion_hi:    str           = ""
    confidence:       int           = 100

class SamikshaFailure(BaseModel):
    code:             str
    severity:         Severity
    title_hi:         str
    title_en:         str
    description_hi:   str
    court_statement:  Optional[str] = None

class AuditReport(BaseModel):
    case_id:               int
    file_hash:             str
    metadata:              CaseMetadata
    section_flags:         dict[str, SectionStatus] = Field(default_factory=dict)
    results:               list[CheckResult]
    total_checks:          int
    passed:                int
    failed:                int
    cannot_verify:         int
    insufficient:          int
    compliance_score:      float
    confidence_score:      float
    risk:                  str
    critical_failures:     list[str]  = Field(default_factory=list)
    suggestions:           list[dict] = Field(default_factory=list)
    insufficient_flag:     bool       = False
    ocr_used:              bool       = False
    generated_at:          datetime   = Field(default_factory=datetime.now)
    lang:                  str        = "hi"

class SamikshaReport(BaseModel):
    samiksha_id:      int
    case_id_court:    Optional[str] = None
    fir_number:       Optional[str] = None
    police_station:   Optional[str] = None
    district:         Optional[str] = None
    io_name:          Optional[str] = None
    verdict:          str           = "acquittal"
    judgment_date:    Optional[str] = None
    failures:         list[SamikshaFailure]
    draft_mail_hi:    Optional[str] = None
    draft_mail_en:    Optional[str] = None
    generated_at:     datetime      = Field(default_factory=datetime.now)

class GraphState(BaseModel):
    file_path:        str
    original_filename: str = "document.pdf"
    phase:            str  = "chargesheet"
    audit_folder:     str  = ""
    lang:             str  = "hi"
    file_hash:       str  = ""
    raw_text:        Optional[str] = None
    clean_text:      Optional[str] = None
    ocr_used:        bool = False
    ocr_quality_ok:  bool = True
    sections:        list[TaggedSection] = Field(default_factory=list)
    section_flags:   dict = Field(default_factory=dict)
    metadata:        Optional[CaseMetadata] = None
    check_results:   list[CheckResult]     = Field(default_factory=list)
    final_report:    Optional[AuditReport] = None
    errors:          list[str] = Field(default_factory=list)