# IAS-system — OpenMemory guide

## Overview
- FastAPI backend (`ias/main.py`, shim `main.py`): SOP audit (`/api/audit`), Samiksha (`/api/samiksha`), rankings (`/api/ranking`, `/api/ranking/samiksha`), and **official supervisory PDF** (`POST /api/reports/audit/{case_id}/official-letter-pdf`) built from supervisor-selected `check_id`s — see `ias/report_generator.generate_audit_official_letter_pdf` and `docs/API.md`.
- OCR: `ias/ocr.py` — PyMuPDF for text PDFs; Sarvam Document Intelligence with Hindi/English retries and broad zip text extraction; Sarvam fallback when native text is short or poor quality.
- Judgment reasoning: `ias/judgment_analyzer.py` — OpenAI-compatible LLM via `LLM_*` / `DEEPSEEK_*` env (fallback to `NVIDIA_*`); regex metadata hints; phrase catalogue + optional LLM flaw extraction (`extract_failures_llm_from_judgment`).
- Frontend `frontend/index.html`: audit checklist column feeds official PDF download; Samiksha optional **area** metadata; ranking dashboard includes Samiksha aggregates.
- Product/engineering docs: `docs/` (PRD, architecture, security, API, phases, PostgreSQL playbook).
- **Phase 3–4:** `ias/middleware_security.SecurityStackMiddleware` — optional Bearer/JWT auth (`IAS_REQUIRE_AUTH`, roles via `IAS_API_TOKEN` / `IAS_ADMIN_TOKEN` / JWT `role` claim); POST rate limit `IAS_RATE_LIMIT_POST_PER_MINUTE`; upload AV hook `IAS_SCAN_COMMAND` in `ias/security_hooks.py`. Frontend localStorage `ias_api_token` patched onto `fetch`.
- **Phase 5:** `ias/templates/official_letter.html` + `ias/html_letter_pdf.py` (Playwright → PDF); `IAS_LETTER_PDF_ENGINE` auto/html/fpdf in `ias/report_generator.prepare_official_letter_bundle` / `generate_audit_official_letter_pdf`. Bulk **`GET /api/export/cases-zip`** + `ias/export_bundle.build_cases_zip` (admin `Depends(require_admin)`). Tokens generated offline: `scripts/generate_api_tokens.py`.

## User defined namespaces
- (none)
