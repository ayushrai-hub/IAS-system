# IAS — HTTP API reference

**Base URL:** `http://127.0.0.1:8000` (default dev)

Unless noted, responses are JSON. Errors use FastAPI `{ "detail": "..." }`.

---

## Health

### `GET /api/health`

Returns `{ "status": "ok", "version": "...", "auth": { "enabled", "protect_reads" }, "rate_limit": { "post_per_minute_per_ip" } }`.

---

## Authentication (when enabled)

Set `IAS_REQUIRE_AUTH=true`. Send:

`Authorization: Bearer <IAS_API_TOKEN | IAS_ADMIN_TOKEN | JWT>`

| Capability | Role |
|------------|------|
| GET `/api/*` | **viewer** (if `IAS_AUTH_PROTECT_READS=true`), else GET may be anonymous |
| POST uploads / reports | **supervisor** or **admin** |
| DELETE | **admin** only |

JWT payload (HS256): include `"role": "viewer"|"supervisor"|"admin"`; optional audience matches `IAS_JWT_AUDIENCE`.

See `docs/INSTRUCTIONS.md` and `.env.example`.

---

## SOP audit

### `POST /api/audit`

Multipart form:

| Field | Type | Required | Notes |
|-------|------|----------|-------|
| `file` | file | yes | PDF |
| `phase` | string | no | `fir` \| `chargesheet` (default `chargesheet`) |
| `lang` | string | no | `hi` \| `en` UI hint |
| `fir_number` | string | no | Overrides OCR metadata |
| `police_station` | string | no | |
| `district` | string | no | |
| `io_name` | string | no | |

**Response:** `AuditReport` JSON (`models.AuditReport`) including `case_id`, `results`, scores.

---

## Cases (history)

### `GET /api/cases?limit=50`

List rows from SQLite `cases`.

### `GET /api/cases/{case_id}`

Returns `{ "case": {...}, "results": [ ... ] }`.

### `DELETE /api/cases/{case_id}`

Deletes case and cascading results.

---

## Reports — audit PDF (summary)

### `GET /api/reports/audit/{case_id}`

Downloads generic audit PDF (all results).  
Generated via `report_generator.generate_audit_report_pdf`.

---

## Reports — official letter PDF (selected checks)

### `POST /api/reports/audit/{case_id}/official-letter-pdf`

**Content-Type:** `application/json`

```json
{
  "include_check_ids": ["CHK_001", "CHK_002"],
  "letter": {
    "recipient_station": "थाना नाम",
    "recipient_officer": "IO / SHO नाम",
    "contact_note": "ईमेल या फोन (आंतरिक संदर्भ)",
    "district_range": "जिला / रेंज",
    "remarks": "संक्षिप्त टिप्पणी"
  },
  "signing_officer": {
    "name": "वैकल्पिक — डिफॉल्ट env से",
    "designation": "पदनाम"
  }
}
```

**Rules:**

- `include_check_ids` must be non-empty; each id must exist on the case.
- Response: `application/pdf` download.

Uses `report_generator.generate_audit_official_letter_pdf`.

---

## Samiksha

### `POST /api/samiksha`

Multipart:

| Field | Type | Notes |
|-------|------|-------|
| `file` | PDF | required |
| `lang` | string | default `hi` |
| `generate_mail` | string | `true`/`false` |
| `area` | string | optional circle / zone (stored on `samiksha_cases.area`) |

**Response:** `SamikshaReport` JSON + `samiksha_id`, paths, OCR diagnostics.

### `GET /api/samiksha?limit=50`

### `GET /api/samiksha/{sid}`

### `GET /api/reports/samiksha/{samiksha_id}`

PDF download.

---

## Analytics

### `GET /api/patterns?min_count=2`

Samiksha pattern rows.

### `GET /api/ranking`

Audit district + IO rankings (SQLite `cases`).

### `GET /api/ranking/samiksha?limit=40`

Returns `{ "units": [ ... ] }` — aggregate failure load by station / district / area / IO from Samiksha tables.

---

## Bulk export (Phase 5)

### `GET /api/export/cases-zip`

| Query param | Default | Notes |
|-------------|---------|-------|
| `limit` | 50 | Max 500 |
| `case_ids` | — | Comma-separated SQLite `cases.id` values |
| `include_pdfs` | true | Embed per-case summary PDF (FPDF) |

**Auth:** When `IAS_REQUIRE_AUTH=true`, requires **admin** Bearer (`IAS_ADMIN_TOKEN` or JWT `role=admin`). With auth off, export is open (LAN pilot only).

Returns `application/zip`.

---

## Hindi DOCX audit bundle

### `POST /api/generate-hindi-report`

JSON body per `ias/main.py` docstring; returns `.docx`.

---

## Static

### `GET /`

Serves `frontend/index.html`.

### `/static/*`

Static assets from `frontend/`.
