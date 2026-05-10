# Product Requirements Document (PRD)

**Product:** Intelligent Audit System (IAS) — MP Police  
**Version:** 1.0 (documentation baseline: May 2026)  
**Audience:** Product owners, compliance officers, engineering, security reviewers  

---

## 1. Executive summary

IAS is a bilingual (Hindi/English UI, Hindi-first outputs for police workflows) system that ingests **scanned PDFs** of investigation documents and **court judgments**, runs **OCR** and **SOP/rule checks**, applies an **AI second-pass review** on ambiguous or critical checkpoints, and produces **structured audit reports** plus **official downstream artefacts** (warning-style letters, printable/PDF bundles). A parallel **Samiksha** module specialises in **judgment critique** against SOP and legal workflow expectations, with **pattern and ranking views** for longitudinal quality oversight.

**Primary outcome:** Repeatable, traceable compliance analysis that supports supervisory correspondence (without replacing judicial or disciplinary authority).

---

## 2. Goals and non-goals

### 2.1 Goals

- Automate first-pass SOP checking against structured rule packs (`sop_db/sop_checks.json`).
- Improve consistency on **CANNOT_VERIFY** and **critical** checks via **batch AI verification** (`ias/ai_pass.py`), with evidence snippets where possible.
- Preserve **audit trails** per upload (folder artefacts: OCR, SOP matches, AI JSON, report JSON).
- Provide **history** for audits and Samiksha runs.
- Generate **official warning-style letters** (no honorifics for addressees) summarising **supervisor-selected** deficiencies, suitable for PDF archival.
- Support **Samiksha** longitudinal analytics: patterns, district rankings (audit), station/IO failure load (judgment-derived).

### 2.2 Non-goals

- The system does **not** adjudicate guilt, impose punishment, or replace court findings.
- AI outputs are **advisory**; human officers remain accountable for final wording and legal validity.
- Fully automated messaging (email/WhatsApp) without human confirmation is **not** required for MVP; clipboard/channel handoff is acceptable.

---

## 3. Personas

| Persona | Needs |
|--------|--------|
| Supervisory officer | Case overview, risk colour, point-wise deficiencies, exportable letter/PDF |
| PS staff / IO | Clear remediation hints, Hindi text, station-facing draft |
| Analyst / QA | History, patterns, rankings, OCR quality warnings |
| Security / IT | Key custody, data residency posture, access control roadmap |

---

## 4. Functional requirements

### 4.1 SOP audit module

| ID | Requirement | Priority |
|----|-------------|----------|
| A-1 | Upload PDF (max size enforced in UI; server should validate). | P0 |
| A-2 | Phase selection: `fir` \| `chargesheet` (extensible). | P0 |
| A-3 | OCR path for scanned docs with quality tier and warnings. | P0 |
| A-4 | Structure extraction → metadata (FIR, PS, district, IO, sections, etc.). | P0 |
| A-5 | SOP engine attaches outcomes per check: PASS/FAIL/CANNOT_VERIFY/INSUFFICIENT_DATA. | P0 |
| A-6 | AI second pass updates subset of checks (CANNOT_VERIFY + critical unrated); marks `ai_reviewed`. | P0 |
| A-7 | Dashboard: counts, risk band, suggestions, sortable checklist rows. | P0 |
| A-8 | Per-row **include-in-report** checkbox for PDF bundle (supervisor selection). | P0 |
| A-9 | Recipient block: recipient station, IO/SHO name, contact hint, district/range, remarks. | P0 |
| A-10 | **Official letter PDF**: merges narrative + selected points; **no honorifics** for addressee; signing block + optional digital signature image from deployment config. | P0 |
| A-11 | Audit history: list, open, delete (with confirmation); persistence in SQLite. | P0 |
| A-12 | Optional Hindi `.docx` generation via Node pipeline (`/api/generate-hindi-report`). | P1 |

### 4.2 Samiksha module

| ID | Requirement | Priority |
|----|-------------|----------|
| S-1 | Upload judgment PDF; OCR; judgment-oriented analysis. | P0 |
| S-2 | Structured failures: code, severity, Hindi description, optional court quote. | P0 |
| S-3 | Draft notice text (mail-style) in Hindi/English where generated. | P1 |
| S-4 | PDF export per report. | P0 |
| S-5 | Pattern view across Samiksha failures (existing patterns table). | P1 |
| S-6 | **Area** (circle/zone) metadata capture for longitudinal grouping. | P1 |
| S-7 | Aggregate API: station/district/IO failure counts across Samiksha cases. | P1 |

---

## 5. Reasoning and justification (government context)

1. **Consistency:** Rule-based SOP checks reduce subjective drift; AI second pass narrows “unknown” states with cited snippets where feasible.
2. **Traceability:** Stored JSON artefacts support RTI-style internal review and model/process audits.
3. **Workload:** Supervisors scale review across districts; patterns highlight systemic training gaps.
4. **Risk communication:** Risk colours and counts prioritise intervention without claiming legal finality.
5. **Language:** Hindi-first outputs align with field workflows; formal letters avoid honorifics where the communication is corrective (configurable copy).

---

## 6. Success metrics (suggested)

- Median time from upload to report < N minutes (environment-dependent).
- Fraction of checks resolved from CANNOT_VERIFY after AI pass.
- Supervisor-reported usefulness survey (quarterly).
- Reduction in repeat failure codes per district (lagging indicator).

---

## 7. Milestones (implementation phases)

See [IMPLEMENTATION_PHASES.md](./IMPLEMENTATION_PHASES.md).

---

## 8. Open decisions

- Authentication/authorisation model (department SSO, RBAC).
- Official letterhead graphics vs plain text PDF.
- Hosting: air-gapped vs cloud; KMS for API keys.
- Retention policy for `storage/` and database backups.

---

## 9. Acceptance criteria (MVP)

- End-to-end audit upload returns persisted case id and renders dashboard.
- AI second pass runs without blocking on moderate OCR (warnings visible).
- Official letter PDF downloads including **only** supervisor-selected rows.
- Samiksha upload returns failures list and downloadable PDF.
- Docs in `/docs` describe architecture, API, security, performance, testing.
