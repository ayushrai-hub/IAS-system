# IAS — Features and workflows

---

## 1. Feature catalogue

### 1.1 SOP audit

| Feature | Description |
|---------|-------------|
| PDF upload | Drag/drop or picker; client-side size guard |
| Phase context | `chargesheet` / `fir` drives applicable rule subsets |
| OCR | Native text first; Sarvam for scans; quality tiers |
| Metadata grid | FIR, PS, district, IO, crime, sections, victim age |
| Rule table | Colour-coded outcomes; AI-reviewed badge |
| Suggestions | Derived remediation hints from failed/uncertain checks |
| Recipient panel | Station, IO/SHO, contact, district/range, remarks |
| History | Sortable list; reopen reconstructs dashboard from DB |
| Exports | Print view; Hindi DOCX; **Official letter PDF** (selected rows) |

### 1.2 AI second pass

- Targets **CANNOT_VERIFY** rows and **critical** checks not yet AI-reviewed.
- Output: Hindi reasons + optional evidence snippet; updates `ai_reviewed`.
- Persisted under audit folder as `ai_analysis.json` when folder present.

### 1.3 Samiksha

| Feature | Description |
|---------|-------------|
| Judgment OCR | Same OCR subsystem as audits |
| Failure extraction | Rules + LLM confirmation thresholds |
| Draft correspondence | Optional bilingual draft blocks |
| Patterns | Aggregated recurring codes |
| Rankings | Audit district table; Samiksha aggregate endpoint |
| Area metadata | Optional circle/zone label for clustering |

---

## 2. End-to-end workflows

### 2.1 Supervisory correction letter (audit)

1. Upload case PDF → pipeline completes.
2. Supervisor reviews FAIL / CANNOT_VERIFY rows with AI badge.
3. Supervisor ticks rows to cite (minimum one).
4. Supervisor completes routing fields (recipient PS, IO/SHO, district/range, remarks).
5. System generates PDF:
   - Formal memo header (organisation label from config)
   - Subject referencing FIR / compliance gap
   - Numbered points (selected checks only), Hindi text
   - No honorifics for addressee (warning tone)
   - Signature block + optional scanned signature image

### 2.2 Judgment-led remediation review (Samiksha)

1. Upload judgment PDF.
2. System extracts failures tied to investigation workflow / SOP mapping where configured.
3. Analyst exports PDF for case file.
4. Analyst uses pattern + aggregate dashboards to schedule training or supervisory actions (outside system).

---

## 3. UI navigation map

- **SOP Audit → New Case Upload** — primary audit flow.
- **SOP Audit → Audit History** — reopen prior audits.
- **Samiksha → New Analysis** — judgment intake.
- **Samiksha → Analysis History** — list prior Samiksha rows.
- **Pattern Analysis** — recurring codes.
- **Ranking Dashboard** — district (audit) + IO table; Samiksha aggregates when UI wired.

---

## 4. State and persistence expectations

- Checkbox selections for PDF are **session-local** unless extended server-side; letter PDF POST sends explicit `check_id` list.
- Recipient panel **Save** uses browser `localStorage` keyed by case id.

---

## 5. Future enhancements (documented only)

- SSO + role-based UI (supervisor vs clerk).
- Server-side “draft letter” versioning per case id.
- Bulk ZIP export for inspections.
- DSC token integration for cryptographic signatures (outside PNG embed).
