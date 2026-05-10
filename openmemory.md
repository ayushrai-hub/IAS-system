# IAS-system — OpenMemory guide

## Overview
- FastAPI backend (`ias/main.py`, shim `main.py`): SOP audit (`/api/audit`), Samiksha (`/api/samiksha`), rankings (`/api/ranking`, `/api/ranking/samiksha`), and **official supervisory PDF** (`POST /api/reports/audit/{case_id}/official-letter-pdf`) built from supervisor-selected `check_id`s — see `ias/report_generator.generate_audit_official_letter_pdf` and `docs/API.md`.
- OCR: `ias/ocr.py` — PyMuPDF for text PDFs (merged when Sarvam output empty/shorter); Sarvam Document Intelligence with Hindi/English retries and broad zip extraction when **`SARVAM_API_SUBSCRIPTION_KEY`** is set. Pure image scans need Sarvam; `/api/samiksha` appends a bilingual hint if text is tiny and the key is missing.
- Judgment reasoning: `ias/judgment_analyzer.py` — OpenAI-compatible LLM via `LLM_*` / `DEEPSEEK_*` env (fallback to `NVIDIA_*`); regex metadata hints (incl. CNR / court fragment); phrase catalogue + optional LLM flaw extraction (`extract_failures_llm_from_judgment`).
- **Samiksha structured AI pass:** `ias/samiksha_ai_pass.py` — primary extraction of court-stated investigative/prosecutorial failures (chunked OCR → JSON); persisted under `storage/audits/audit_*/samiksha_ai.json` after upload; maps severities to `critical`/`major`/`minor` and drives `risk_band` (RED/AMBER/GREEN) in `ias/samiksha.py`.
- **Samiksha official PDF:** `POST /api/reports/samiksha/{sid}/official-letter-pdf` with `include_failure_ids` — `ias/report_generator.py` (`prepare_samiksha_official_letter_bundle`, `generate_samiksha_official_letter_pdf`); reuses `ias/templates/official_letter.html` with `samiksha_mode` + `judgment_lines`.
- **Samiksha Hindi DOCX (audit-style Word):** `POST /api/generate-hindi-samiksha-report` — JSON body includes metadata plus **`selected_failures`** (may be empty for metadata-only DOCX); subprocess runs `hindi_report/generateHindiSamikshaReport.js`. Frontend **नई समीक्षा**: optional **`judgment_paste`** form field merges pasted judgment text when PDF OCR is weak so the AI pass still runs.
- **Samiksha patterns (P1):** `GET /api/samiksha/patterns/by-category` — `ias/db.py` `get_samiksha_failure_patterns_grouped()` aggregates `failure_code` counts by `category` across `samiksha_failures`.
- Frontend `frontend/index.html`: audit checklist column feeds Hindi DOCX + official PDF; Samiksha checklist feeds official PDF + **हिंदी रिपोर्ट (.docx)**; Samiksha optional **area** metadata; ranking dashboard includes Samiksha aggregates.
- Product/engineering docs: `docs/` (PRD, architecture, security, API, phases, PostgreSQL playbook).
- **Phase 3–4:** `ias/middleware_security.SecurityStackMiddleware` — optional Bearer/JWT auth (`IAS_REQUIRE_AUTH`, roles via `IAS_API_TOKEN` / `IAS_ADMIN_TOKEN` / JWT `role` claim); POST rate limit `IAS_RATE_LIMIT_POST_PER_MINUTE`; upload AV hook `IAS_SCAN_COMMAND` in `ias/security_hooks.py`. Frontend localStorage `ias_api_token` patched onto `fetch`.
- **Phase 5:** `ias/templates/official_letter.html` + `ias/html_letter_pdf.py` (Playwright → PDF); `IAS_LETTER_PDF_ENGINE` auto/html/fpdf in `ias/report_generator.prepare_official_letter_bundle` / `generate_audit_official_letter_pdf`. Bulk **`GET /api/export/cases-zip`** + `ias/export_bundle.build_cases_zip` (admin `Depends(require_admin)`). Tokens generated offline: `scripts/generate_api_tokens.py`.

## User defined namespaces
- (none)
