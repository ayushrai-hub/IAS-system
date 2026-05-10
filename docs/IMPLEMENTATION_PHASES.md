# IAS — Phased implementation plan

This plan aligns engineering delivery with the PRD. Phases are sequential; some backlog items can overlap.

---

## Phase 0 — Documentation and baseline audit ✅

**Deliverables**

- `/docs/*` PRD, architecture, API, security, performance, testing, instructions.
- README links to docs.

**Exit criteria:** New engineer can run stack from docs alone.

---

## Phase 1 — Official supervisory PDF + selection UX ✅

**Scope**

- POST `/api/reports/audit/{case_id}/official-letter-pdf`.
- `report_generator.generate_audit_official_letter_pdf` with:
  - Hindi narrative blocks
  - Numbered findings from **supervisor-selected** `check_id`s
  - No honorific addressee wording
  - Config-driven signing officer defaults + optional signature image embed
- Frontend: **Full Report PDF** button; checkbox column labelled for inclusion; validation if empty selection.

**Exit criteria:** Supervisor can produce an archival PDF reflecting only chosen rows.

---

## Phase 2 — Samiksha longitudinal metadata ✅

**Scope**

- DB column `area` (nullable) on `samiksha_cases` (+ migration).
- Upload form field + API passthrough (`POST /api/samiksha` multipart `area`).
- `GET /api/ranking/samiksha` aggregates failures by station/district/area/IO.

**Exit criteria:** Analyst can sort recurring failure load across judgments.

---

## Phase 3 — AuthN / AuthZ ✅ (baseline)

**Delivered**

- `ias/middleware_security.SecurityStackMiddleware` + `ias/auth.py`: optional `IAS_REQUIRE_AUTH`.
- Bearer tokens: `IAS_API_TOKEN` (+ role `IAS_API_TOKEN_ROLE` = `viewer`|`supervisor`), `IAS_ADMIN_TOKEN` (admin / deletes).
- JWT optional: `IAS_JWT_SECRET`, claim `role`: `viewer`|`supervisor`|`admin`; optional `IAS_JWT_AUDIENCE`.
- RBAC: **viewer** = read-only API when `IAS_AUTH_PROTECT_READS=true`; **supervisor** = POST uploads & reports; **admin** = DELETE.
- Public without token: `/`, `/static/*`, `/docs`, `/openapi.json`, `/redoc`, `/api/health`, and **GET `/api/*`** unless `IAS_AUTH_PROTECT_READS=true`.
- UI: sidebar **API token** stores `localStorage` + global `fetch` sends `Authorization` header.

**Exit criteria:** With `IAS_REQUIRE_AUTH=true`, unauthenticated POST/DELETE receive 401/403.

---

## Phase 4 — Compliance hardening ✅ (partial)

**Delivered**

- Optional AV hook: `IAS_SCAN_COMMAND` (`{}` or `%s` for file path) via `ias/security_hooks.scan_upload_if_configured` on audit & Samiksha uploads.
- In-memory POST rate limit: `IAS_RATE_LIMIT_POST_PER_MINUTE` (per client IP, **process-local** — use Redis/proxy in real prod).
- Playbook: [POSTGRESQL_MIGRATION.md](./POSTGRESQL_MIGRATION.md).

**Still open**

- Central audit log shipping (SIEM).
- Redis-backed rate limits; ClamAV socket integration without shell.

---

## Phase 5 — Reporting polish ✅ (baseline)

**Delivered**

- **HTML letterhead → PDF:** `ias/templates/official_letter.html` + `ias/html_letter_pdf.py` (Playwright Chromium). Env `IAS_LETTER_PDF_ENGINE`: `auto` (try HTML then FPDF), `html`, or `fpdf`. Shared payload via `prepare_official_letter_bundle()` in `ias/report_generator.py`.
- **Bulk ZIP:** `GET /api/export/cases-zip` — `manifest.json`, `cases/case_{id}.json`, optional `case_{id}_summary.pdf`. **Admin-gated** when auth on (`ias/deps.require_admin`). UI: Audit History → **ZIP export (admin)**.
- **Supervisor / admin secrets:** `python scripts/generate_api_tokens.py` — tokens are **not** issued by the API; you generate and set them in `.env`.

**Operational**

- Install browsers once: `pip install playwright && playwright install chromium`

**Still open**

- Department-approved pixel-perfect assets (logo SVG, exact margins) — swap HTML/CSS in `ias/templates/official_letter.html`.

---

## Tracking

Use issue tracker labels: `phase-1`, `phase-2`, … Align UX copy with Hindi glossaries approved by department.
