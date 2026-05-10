# IAS — System architecture

---

## 1. High-level diagram

```mermaid
flowchart LR
  subgraph client [Browser]
    UI[index.html]
  end
  subgraph api [FastAPI ias/main.py]
    R1["POST /api/audit"]
    R2["POST /api/samiksha"]
    R3["Reports PDF"]
  end
  subgraph pipeline_audit [Audit pipeline ias/graph.py]
    OCR[ias/ocr.py]
    STR[ias/structure.py]
    SOP[ias/sop_engine.py]
    AI[ias/ai_pass.py]
    SCR[ias/report.py]
    DBW[(SQLite cases/results)]
  end
  subgraph pipeline_sam [Samiksha ias/samiksha.py]
    JA[ias/judgment_analyzer.py]
    SMB[(SQLite samiksha_*)]
  end
  UI --> R1
  UI --> R2
  R1 --> OCR --> STR --> SOP --> AI --> SCR --> DBW
  R2 --> OCR
  OCR --> JA --> SMB
  R3 --> DBW
  R3 --> SMB
```

---

## 2. Component responsibilities

### 2.1 FastAPI surface (`ias/main.py`; root `main.py` is a shim for `uvicorn main:app`)

- Serves static SPA (`frontend/index.html` at `/`, assets under `/static`).
- Accepts multipart uploads for audit and Samiksha.
- Exposes listing/detail/delete for audits and Samiksha.
- Proxies optional Node-based DOCX generation.

### 2.2 Audit pipeline (`ias/graph.py`)

Compiled LangGraph with linear edges:

1. **node_ocr** — extracts text; records quality signals.
2. **node_structure** — builds `CaseMetadata` + `TaggedSection` list.
3. **node_sop** — evaluates checks; persists `sop_matches.json` under audit folder when configured.
4. **node_ai** — batch LLM pass (`ai_pass.run_ai_pass`).
5. **node_score** — aggregates scores, saves case + results to SQLite, writes `report.json` under audit folder.

### 2.3 Samiksha pipeline (`ias/samiksha.py`)

- Uses OCR output text from shared `ocr.run_ocr`.
- Invokes judgment-specific extractors and optional LLM confirmations.
- Persists parent row + failure rows; increments pattern counters.

### 2.4 Persistence

| Store | Contents |
|-------|----------|
| SQLite `cases` / `results` | Normalised audit outcomes |
| SQLite `samiksha_cases` / `samiksha_failures` | Judgment analyses |
| SQLite `samiksha_patterns` | Recurring failure tracking |
| Filesystem `storage/audits/audit_{id}/` | PDF copy + intermediate JSON |

---

## 3. Data models (conceptual)

- **CheckResult** — atomic SOP outcome line with severity, Hindi reason, AI flags.
- **AuditReport** — aggregate view returned to UI and PDF generators.
- **SamikshaReport** — judgment failures list + optional mails.

See `ias/models.py` for schema parity.

---

## 4. External dependencies

- **Sarvam** — Document OCR API (scanned PDFs).
- **OpenAI-compatible LLM** — Structure, AI second pass, judgment reasoning (vendor via env).

---

## 5. Deployment views

- **Single-node MVP:** one FastAPI process + local SQLite + local `storage/`.
- **Hardened:** reverse proxy TLS, secrets via KMS, read-only backups, virus scan on upload bucket.

---

## 6. Extension points

- New phases or crime types → `sop_db/sop_checks.json` + `SECTION_CRIME_MAP`.
- Replace FPDF2 with WeasyPrint/HTML templates if pixel-perfect letterhead required.
- Auth middleware wrapping `/api/*` (not enabled in upstream OSS baseline).
