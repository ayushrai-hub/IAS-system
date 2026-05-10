# IAS — Instructions for operators and implementers

This document explains **how to run** the system and **how implementation artefacts map** to folders in the repository.

---

## Supervisor token (FAQ)

**The application does not create or return a “supervisor token” for you.**  
When you enable `IAS_REQUIRE_AUTH=true`, you choose shared secrets and put them in `.env`:

| Variable | Role |
|----------|------|
| `IAS_API_TOKEN` | **Supervisor** (default) or **viewer** if `IAS_API_TOKEN_ROLE=viewer` — can POST uploads/reports |
| `IAS_ADMIN_TOKEN` | **Admin** — DELETE + ZIP export |

Generate random values:

```bash
python scripts/generate_api_tokens.py
```

Copy the printed lines into `.env`, restart the server, then paste the **supervisor** token into the UI sidebar **API token** field (stored locally as `ias_api_token`). Use the **admin** token only for destructive/export actions when calling the API directly or via a separate secure client.

---

## 1. Repository layout (authoritative)

| Path | Purpose |
|------|---------|
| `main.py` (repo root) | Shim: re-exports `app` so `uvicorn main:app` matches docs |
| `ias/main.py` | FastAPI app: routes for audit, Samiksha, reports, static frontend |
| `ias/graph.py` | LangGraph pipeline: OCR → structure → SOP → AI pass → score → persist |
| `ias/ocr.py` | PDF text extraction + Sarvam OCR path |
| `ias/structure.py` | Heuristic / LLM-assisted structure tagging |
| `ias/sop_engine.py` | Rule matching vs `sop_db/sop_checks.json` |
| `ias/ai_pass.py` | Batch AI verification for ambiguous/critical checks |
| `ias/report.py` | Scoring, suggestions |
| `ias/report_generator.py` | FPDF2 Hindi-capable PDFs (audit + Samiksha + official letter) |
| `ias/samiksha.py` | Judgment pipeline |
| `ias/judgment_analyzer.py` | Metadata + failure extraction helpers |
| `ias/db.py` | SQLite + SQLAlchemy migrations for `audits` |
| `ias/models.py` | Pydantic + SQLAlchemy models |
| `ias/config.py` | Environment-driven configuration |
| `frontend/index.html` | Single-page UI |
| `storage/` | Runtime uploads and per-audit folders (typically gitignored) |
| `docs/` | Architecture, PRD, API, security, testing |

---

## 2. Environment setup

1. Python **3.12+** recommended.
2. Create venv and install: `pip install -r requirements.txt`
3. Copy `.env.example` → `.env` and set:
   - `SARVAM_API_SUBSCRIPTION_KEY` — OCR for scans
   - One of `LLM_API_KEY`, `DEEPSEEK_API_KEY`, or `NVIDIA_API_KEY` with matching base URL/model
4. Optional letter/signing (see `ias/config.py`):
   - `IAS_ORGANIZATION_LABEL`
   - `IAS_SIGNING_OFFICER_NAME`
   - `IAS_SIGNING_OFFICER_DESIGNATION`
   - `IAS_DIGITAL_SIGNATURE_PATH` — PNG/JPG scanned signature on disk (server-side path only)
5. **Production auth** (optional): `IAS_REQUIRE_AUTH=true`, set `IAS_API_TOKEN` (supervisor or viewer via `IAS_API_TOKEN_ROLE`) and `IAS_ADMIN_TOKEN` for deletes; or use `IAS_JWT_SECRET` + JWT `role` claim. Enable read protection with `IAS_AUTH_PROTECT_READS=true`. Pilot UI stores Bearer token under sidebar **API token**.
6. **Rate limit:** `IAS_RATE_LIMIT_POST_PER_MINUTE` (integer; 0 = off).
7. **Upload scan:** `IAS_SCAN_COMMAND` with `{}` or `%s` for PDF path (e.g. ClamAV wrapper).

Initialize DB (if needed):

```bash
python -c "from db import init_db; init_db()"
```

Run API:

```bash
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`.

### HTML branded official PDF (Phase 5)

After `pip install playwright`, install Chromium once:

```bash
playwright install chromium
```

Set `IAS_LETTER_PDF_ENGINE=auto` (default) to prefer HTML/Playwright for official letters, with automatic fallback to FPDF if Playwright is missing.

---

## 3. Operator workflow — SOP audit

1. **New Case Upload:** choose PDF; optionally fill FIR / PS / District / IO if OCR missed them.
2. Wait for pipeline steps (OCR → structure → SOP → AI second pass → report).
3. Review **risk** banner and counts.
4. Expand technical rows if needed (**Show technical detail**).
5. For each deficiency row to cite in a supervisory letter, tick **Include in report** (checkbox column).
6. Fill **Recipient station**, **IO/SHO name**, **District / Range**, **Contact**, **Remarks**.
7. Click **पूर्ण रिपोर्ट PDF / Full Report PDF** — downloads official-style PDF (selected points only).
8. Use **Hindi Report (.docx)** when a Word workflow is required internally.
9. **Save** caches recipient fields locally in the browser; **Send to Station** opens WhatsApp/email or copies text (human confirms).

---

## 4. Operator workflow — Samiksha

1. Upload judgment PDF under **Samiksha → New Analysis**.
2. Optionally enter **Area / Zone** when exposed in UI (metadata for aggregation).
3. Review numbered failures and court quotes.
4. Download Samiksha PDF from API/history as deployed.
5. Use **Pattern Analysis** and **Ranking** dashboards for longitudinal views.

---

## 5. Implementer notes

- **Persisted audit case id** lives in SQLite `cases` + `results`; upload tracking may also create `audits` rows — treat `case_id` from `AuditReport` as the primary analytics key for SOP audits.
- **Official letter PDF** is generated server-side from DB-backed results plus POSTed recipient/signing payload (see `docs/API.md`).
- **Do not** embed API keys in PDFs or frontend; signing image path is server-local only.

---

## 6. Troubleshooting

| Symptom | Likely cause |
|---------|----------------|
| OCR empty | Missing Sarvam key, corrupt PDF, or image-only scan at low DPI |
| AI pass unchanged | No qualifying checks in batch (all PASS or pipeline error — check logs) |
| PDF squares instead of Hindi | Install Devanagari font under `fonts/` or rely on system Arial Unicode |
| Letter PDF rejected | No checkboxes selected — select ≥1 row |
