# IAS — Intelligent Audit System: Architecture & Workflow

## 1. Project Overview

**IAS (Intelligent Audit System)** is an AI-powered platform for auditing Indian police investigation case files (FIRs and chargesheets) and court judgments. It is designed to identify compliance gaps, SOP violations, and potential acquittal risks before cases reach court.

The system serves two primary functions:

| Feature | SOP Checker | Samiksha |
|---|---|---|
| **Input** | FIR/Chargesheet PDF | Court judgment PDF |
| **Output** | Compliance score, risk rating, check results | Failure categories, draft notice |
| **Purpose** | Pre-court investigation audit | Post-acquittal failure analysis |
| **Core Logic** | Rule engine + AI verification | AI-based failure classification |

## 2. Architecture Decisions

### 2.1 Why FastAPI instead of Flask?

- Native async support for file uploads and concurrent processing.
- Automatic OpenAPI/Swagger docs at `/docs`.
- Pydantic models for request/response validation (same models used across the stack).
- Type hints built into the framework, reducing bugs.

### 2.2 Why LangGraph?

- The audit pipeline has 5 sequential steps (OCR → Structure → SOP → AI → Score). LangGraph makes this explicit as a DAG.
- Each node is a pure function receiving/returning state, making testing and debugging trivial.
- Easy to add branching later (e.g., skip AI pass if SOP engine passes everything).
- State is typed via `GraphState` Pydantic model — full IDE support with autocomplete.

### 2.3 Why NVIDIA NIM (OpenAI-compatible)?

- NVIDIA NIM provides the same API as OpenAI but runs on Indian infrastructure.
- Allows flexibility to swap models (Llama, Mistral, etc.) by changing a config key.
- Response format with `"type": "json_object"` ensures structured JSON output, critical for parsing.

### 2.4 Why Sarvam AI OCR?

- Native support for Hindi + English mixed documents (police files are typically हिंग्लिश).
- Document Intelligence API specifically designed for Indian legal documents.
- Handles scanned PDFs where PyMuPDF fails (images instead of selectable text).

### 2.5 Why Dual OCR Strategy (PyMuPDF + Sarvam)?

```mermaid
graph LR
    A[PDF Input] --> B{Real text?}
    B -->|Yes| C[PyMuPDF]
    B -->|No| D[Sarvam OCR]
    C --> E{Quality OK?}
    E -->|Yes| F[Clean text]
    E -->|No| D
    D --> F
```

- PyMuPDF is free and instant for digital PDFs.
- Sarvam is paid and slower, reserved for scanned documents.
- Fallback logic in `ocr.py` ensures cost efficiency without sacrificing quality.

### 2.6 Why SQLite (via SQLAlchemy)?

- Zero configuration — no database server to install.
- Sufficient for single-instance deployment (police station level).
- SQLAlchemy allows migration to PostgreSQL later if needed.
- The `Audit` model uses SQLAlchemy ORM while legacy queries use raw `sqlite3` — a pragmatic hybrid.

### 2.7 Why Police Hindi as Primary Language?

- All output reasons, suggestions, and mail drafts are in Police Hindi (`police हिंदी`).
- English is preserved in code identifiers and metadata fields only.
- This ensures field officers can read and act on reports without translation.

## 3. System Architecture

### 3.1 High-Level Architecture

```
┌─────────────┐     ┌──────────────┐     ┌──────────────┐
│   Browser   │────▶│  FastAPI     │────▶│  LangGraph   │
│ (index.html)│     │  (main.py)   │     │  (graph.py)  │
└─────────────┘     └──────────────┘     └──────────────┘
                            │                     │
                            ▼                     ▼
                     ┌──────────────┐     ┌──────────────┐
                     │   SQLite DB  │     │   Storage/   │
                     │  (ias.db)    │     │   Folder     │
                     └──────────────┘     └──────────────┘
```

### 3.2 LangGraph Pipeline (SOP Checker)

```
GraphState
  │
  ▼
[1] OCR ────────────────────────────────────────────
  │  run_ocr()                                        │
  │  Input: PDF path                                   │
  │  Output: raw_text, clean_text, file_hash           │
  │  Quality gate: ok/not_ok → continues regardless   │
  ▼                                                   │
[2] Structure ────────────────────────────────────────────│
  │  extract_structure()                                │
  │  Input: clean_text                                  │
  │  Output: CaseMetadata, TaggedSection[], section_flags│
  │  AI call (NVIDIA NIM) to extract:                   │
  │    - FIR number, police station, district           │
  │    - IPC sections, IO name, accused/victim info     │
  │    - Tagged sections (FIR, arrest, seizure, etc.)   │
  ▼                                                   │
[3] SOP Engine ────────────────────────────────────────────│
  │  run_sop_engine()                                   │
  │  Input: crime_type, phase, sections, section_flags  │
  │  Rule engine (no AI):                               │
  │    - Loads SOP checks from sop_checks.json          │
  │    - Matches keyword groups against sections        │
  │    - Returns: PASS/FAIL/CANNOT_VERIFY per check     │
  ▼                                                   │
[4] AI Pass ────────────────────────────────────────────────│
  │  run_ai_pass()                                      │
  │  Input: CANNOT_VERIFY checks + sections             │
  │  Batch AI call to confirm/overrule rule engine      │
  │  Output: updated CheckResult list                   │
  ▼                                                   │
[5] Score ────────────────────────────────────────────────────│
  │  score() + generate_suggestions()                   │
  │  Calculates:                                         │
  │    - Compliance score (weighted)                     │
  │    - Confidence score (penalty for AI/weak checks)   │
  │    - Risk: RED/YELLOW/GREEN                          │
  │  Persists to SQLite                                  │
  │  Returns: AuditReport (final output)                 │
  ▼
END
```

### 3.3 Samiksha Pipeline (Judgment Analysis)

```
Input: Judgment PDF
  │
  ▼
[1] OCR (same as SOP checker — run_ocr)
  │
  ▼
[2] Metadata Extraction (AI)
  │  - case_id_court, FIR number, station, district, verdict
  │
  ▼
[3] Court Reasoning Extraction (AI)
  │  - Extracts only the acquittal reasoning section
  │
  ▼
[4] Failure Classification (Rule + AI)
  │  - Matches court language against predefined failure categories
  │  - Categorized as critical/major/minor
  │
  ▼
[5] Draft Mail Generation (AI, optional)
  │  - Generates official notice in Police Hindi
  │
  ▼
Output: SamikshaReport
```

## 4. API Models (Pydantic)

### 4.1 Core Models (`models.py`)

| Model | Purpose | Key Fields |
|---|---|---|
| `AuditReport` | SOP Checker final output | case_id, compliance_score, risk, results[], suggestions[] |
| `SamikshaReport` | Samiksha final output | verdict, failures[], draft_mail_hi |
| `CheckResult` | Individual SOP check result | check_id, outcome (PASS/FAIL/CANNOT_VERIFY/INSUFFICIENT_DATA), severity |
| `SamikshaFailure` | Individual judgment failure | code, severity, court_statement |
| `CaseMetadata` | Case metadata extracted from document | fir_number, police_station, sections_invoked, io_name, victim info |
| `TaggedSection` | Tagged text block | section_type (fir/arrest/seizure/etc.), text, confidence, status |
| `GraphState` | LangGraph pipeline state | All intermediate data flowing through nodes |
| `Audit` | SQLAlchemy ORM model | Upload info, status, OCR quality |

### 4.2 Outcome Types

```python
Outcome  = Literal["PASS","FAIL","CANNOT_VERIFY","INSUFFICIENT_DATA"]
Severity = Literal["critical","major","minor"]
```

### 4.3 API Endpoints

| Endpoint | Method | Description |
|---|---|---|
| `/api/audit` | POST | Upload & audit FIR/chargesheet PDF |
| `/api/samiksha` | POST | Upload & analyze court judgment PDF |
| `/api/cases` | GET | List all audited cases |
| `/api/cases/{id}` | GET | Get case details + check results |
| `/api/samiksha` | GET | List all samiksha reports |
| `/api/samiksha/{sid}` | GET | Get samiksha report with failures |
| `/api/patterns` | GET | Get recurring failure patterns (across cases) |
| `/api/ranking` | GET | District & IO ranking by compliance score |
| `/api/health` | GET | Health check |
| `/api/audit/{audit_id}` | DELETE | Delete audit and its folder |

## 5. SOP Engine Design (`sop_engine.py`)

### 5.1 Key Design Decisions

**Rule-based (no AI)**: The SOP engine uses keyword matching against tagged sections. This ensures:
- Deterministic results — same input = same output.
- Zero cost per check (no API calls).
- Transparent logic — officers can understand why a check passed/failed.

**Negative detection first**: Before checking for required keywords, the engine checks for negative phrases (e.g., "not recovered", "no witness"). If found, the check immediately FAILs.

**Section-aware matching**: Each SOP check targets specific sections (`section_target: ["arrest", "seizure"]`). If a target section is MISSING from the document, the check becomes CANNOT_VERIFY instead of FAIL.

**AI fallback**: Checks with `always_ai: true` that match keywords get CANNOT_VERIFY instead of PASS, deferring to the AI pass for semantic verification.

### 5.2 Check Structure (from `sop_checks.json`)

```json
{
  "check_id": "chk_arrest_01",
  "sop_number": 8,
  "group": "B",
  "phase": "chargesheet",
  "severity": "critical",
  "section_target": ["arrest"],
  "keywords_required": [["गिरफ्तार", "arrested"], ["तारीख", "date"]],
  "keywords_negative": ["नहीं गिरफ्तार", "not arrested"],
  "always_ai": true,
  "suggestion_hi": "सुझाव..."
}
```

### 5.3 Crime-to-Group Mapping

Each crime type (murder, rape, POCSO, etc.) maps to specific SOP groups (A through H). Only checks in those groups run:

```
murder → [A, B, C, D, E]
rape   → [A, C, D, E, F]
POCSO  → [A, C, D, E, F, H]
cyber  → [A, C, D, G]
```

## 6. AI Pass Design (`ai_pass.py`)

### 6.1 Batching Strategy

All CANNOT_VERIFY checks are sent in a **single** AI call. This:
- Reduces API costs (one call instead of N calls).
- Gives the AI full context of all checks simultaneously.
- Returns structured JSON with verdicts for all checks.

### 6.2 Prompt Engineering

- System prompt: "You are a senior police compliance reviewer. Answer in Hindi only."
- Output format: `{"results": [{"check_id": "...", "verdict": "PASS|FAIL|CANNOT_VERIFY", "reason_hi": "..."}]}`
- Instructions: "If not in text, CANNOT_VERIFY. Do not assume facts."

### 6.3 Fallback

If AI call fails (network, timeout, malformed JSON), the original rule-engine results are preserved. The pipeline never crashes on AI failure.

## 7. Storage & Persistence

### 7.1 Folder Structure

```
storage/
├── audits/
│   └── audit_{id}/
│       ├── original.pdf         # Uploaded PDF
│       ├── raw_ocr.txt          # Raw OCR output
│       ├── clean_ocr.txt        # Normalized OCR text
│       ├── sop_matches.json     # SOP check results
│       ├── ai_analysis.json     # AI verification results
│       └── report.json          # Final AuditReport
├── uploads/
├── ocr_raw/
├── ocr_clean/
├── ai_analysis/
├── sop_matches/
└── reports/
```

### 7.2 Database Tables

| Table | Purpose |
|---|---|
| `cases` | SOP Checker case records with metadata & scores |
| `results` | Individual SOP check results linked to cases |
| `samiksha_cases` | Samiksha judgment analysis reports |
| `samiksha_failures` | Individual failure categories per samiksha |
| `samiksha_patterns` | Recurring failure patterns across districts |
| `logs` | Audit trail of all pipeline actions |
| `audits` | Upload audit records (SQLAlchemy ORM) |

### 7.3 Persistence Strategy

Every node in the LangGraph pipeline persists its output:
- OCR: `raw_ocr.txt`, `clean_ocr.txt`
- SOP Engine: `sop_matches.json`
- AI Pass: `ai_analysis.json`
- Score: `report.json` + SQLite database

This ensures full auditability — every decision can be traced back to the source data.

## 8. OCR Quality Handling

### 8.1 Quality Tiers

| Quality | Meaning | Action |
|---|---|---|
| Good | Reliable extraction | Proceed normally |
| Moderate | Minor garbage | Warning logged, proceed |
| Poor | Low confidence | Warning logged, partial analysis generated |
| Critical | Corrupted | Fallback to Sarvam OCR |

### 8.2 Key Principle

**The pipeline NEVER fails due to OCR quality.** Low-quality OCR generates warnings and continues with partial results. This is enforced at multiple levels:

```python
# In samiksha.py — explicit comment:
# DO NOT FAIL
# DO NOT RETURN
# DO NOT RAISE EXCEPTION
clean_text += "\n partial judgement detected "
```

### 8.3 Garbage Detection

```python
GARBAGE_PATTERNS = ["qRI", "q-{", "fr.", "w.w", ...]
```

These patterns indicate corrupted/scanned PDF text. The garbage score determines the quality tier.

## 9. Scoring System

### 9.1 Weighted Scoring

```
critical check = 5 points
major check    = 3 points
minor check    = 1 point

compliance_score = (earned_points / possible_points) × 100

Where:
- PASS earns points
- FAIL loses points
- CANNOT_VERIFY and INSUFFICIENT_DATA are excluded from both numerator and denominator
```

### 9.2 Confidence Score

```
base: 100
penalties:
  - AI-reviewed check: -2 each (max -20)
  - Weak/missing check: -3 each (max -15)
```

### 9.3 Risk Classification

| Condition | Risk |
|---|---|
| Any critical FAIL OR score < 40% | RED |
| Score < 70% | YELLOW |
| Score >= 70% | GREEN |

## 10. Samiksha Failure Categories

Failures are defined in `sop_checks.json` under `samiksha_failures`:

| Category | Examples | Severity |
|---|---|---|
| Investigation failures | Delayed FIR, no arrest, missing witnesses | Critical |
| Evidence handling | Missing FSL, broken chain of custody | Major |
| Procedural issues | Missing signatures, improper sections | Minor |

Each failure has Hindi/English titles and trigger phrases for rule-based matching.

## 11. Key Design Principles

1. **Resilience** — No single point of failure. OCR failure, AI failure, or network issues never crash the pipeline.
2. **Cost efficiency** — Rule engine handles 80%+ of checks. AI only for ambiguous cases.
3. **Auditability** — Every node persists its output. Every action is logged with timestamps.
4. **Determinism** — Rule engine is 100% deterministic. AI results are preserved per execution.
5. **Hindi-first** — All user-facing output in Police Hindi. English only in code.
6. **Graceful degradation** — Poor OCR → partial analysis → still returns a result.

## 12. Data Flow Diagrams

### 12.1 SOP Checker Request Flow

```
User Uploads PDF
       │
       ▼
main.py: /api/audit
  │  - Validate file type (PDF only)
  │  - Create Audit record in DB
  │  - Create audit folder
  │  - Save PDF to storage/audits/audit_{id}/original.pdf
  │
  ▼
graph.py: run_audit()
  │  - Build GraphState
  │  - Invoke LangGraph
  │
  ▼
Node 1: OCR ────────────────────────────────
  │  - PyMuPDF → extract text             │
  │  - If scanned or quality fails → Sarvam│
  │  - Normalize text (OCR corrections)    │
  │  - Save raw_ocr.txt + clean_ocr.txt    │
  ▼
Node 2: Structure ──────────────────────────────
  │  - AI extracts metadata & tagged sections │
  │  - Fallback regex for FIR number/station │
  │  - Detect crime type from IPC sections   │
  ▼
Node 3: SOP Engine ──────────────────────────────
  │  - Run relevant checks (by crime group)   │
  │  - Keyword matching on sections           │
  │  - Negative detection                     │
  │  - Save sop_matches.json                  │
  ▼
Node 4: AI Pass ───────────────────────────────
  │  - Batch verify CANNOT_VERIFY checks     │
  │  - AI in Police Hindi only               │
  │  - Save ai_analysis.json                 │
  ▼
Node 5: Score ───────────────────────────────
  │  - Calculate scores & risk               │
  │  - Save to SQLite (cases + results)      │
  │  - Save report.json                      │
  │  - Return AuditReport to API             │
  ▼
main.py: Return JSON response
```

### 12.2 Samiksha Request Flow

```
User Uploads Judgment PDF
       │
       ▼
main.py: /api/samiksha
  │  - Save PDF to storage/audits/audit_{id}/
  │  - Run OCR
  │  - Return SamikshaReport as JSON
  │
  ▼
samiksha.py: run_samiksha()
  │  - Extract metadata (AI)
  │  - Extract court reasoning (AI)
  │  - Classify failures (rule-based phrase matching)
  │  - Generate draft mail (optional, AI)
  │  - Save to SQLite (samiksha_cases + samiksha_failures)
  │  - Update pattern database
  │
  ▼
Return SamikshaReport JSON
```

## 13. Configuration (`config.py`)

### 13.1 Environment Variables

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `NVIDIA_API_KEY` | Yes | — | NVIDIA NIM API key (`nvapi-...`) |
| `NVIDIA_BASE_URL` | No | `https://integrate.api.nvidia.com/v1` | NVIDIA API endpoint |
| `NVIDIA_MODEL` | No | `meta/llama-3.1-70b-instruct` | AI model |
| `SARVAM_API_SUBSCRIPTION_KEY` | Yes | — | Sarvam OCR key (`sk_...`) |

### 13.2 Tunable Parameters

| Parameter | Default | Purpose |
|---|---|---|
| `PYMUPDF_MIN_CHARS` | 200 | Min chars for PyMuPDF to be usable |
| `HINDI_WORD_MIN_RATIO` | 0.15 | Min Hindi character ratio |
| `OCR_CONFIDENCE_MIN` | 0.55 | OCR confidence threshold |
| `MAX_TEXT_FOR_AI` | 6000 | Max text length sent to AI (truncated if longer) |

## 14. Frontend (`frontend/index.html`)

The frontend is a single-page HTML application served by FastAPI. It provides:
- File upload interface for both SOP Checker and Samiksha
- Results display with compliance scores, risk badges, and check details
- Samiksha failure reports with draft mail

No build step required — pure HTML/CSS/JavaScript.

## 15. Error Handling Strategy

| Layer | Strategy |
|---|---|
| API (`main.py`) | Try/except with HTTPException(500). Rollback DB on failure. |
| LangGraph (`graph.py`) | Each node wraps calls in try/except. Returns state with errors[]. |
| OCR (`ocr.py`) | Falls back to Sarvam if PyMuPDF fails. Never raises — returns error state. |
| Structure (`structure.py`) | Returns empty metadata + general section on AI failure. |
| SOP Engine (`sop_engine.py`) | Pure logic, no external calls. Cannot fail. |
| AI Pass (`ai_pass.py`) | Returns original results on API failure. Pipeline continues. |
| Samiksha (`samiksha.py`) | Returns empty report on failure. Never crashes. |

## 16. Security Considerations

- API keys stored in `.env` (never committed to git).
- PDF uploads stored in `storage/` directory (gitignored).
- SQLite database file (gitignored).
- All file I/O uses `Path` from `pathlib` (no shell injection).
- Filename sanitization via `_secure_filename()`.
- CORS middleware allows all origins (local deployment assumption).