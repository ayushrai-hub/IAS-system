# IAS — Performance and scalability

---

## 1. Latency contributors

| Stage | Dominant cost | Notes |
|-------|---------------|-------|
| OCR (scan) | Sarvam API RTT + page count | Bound `PREPROCESS_MAX_PAGES` / server timeout |
| Structure extraction | LLM if enabled | Chunk caps in config |
| SOP engine | CPU JSON/rule loop | Linear in checks × sections |
| AI second pass | Single batched LLM call | Token limit `MAX_TEXT_FOR_AI` truncates case text |
| Samiksha | OCR + multi-step LLM | Chunk limits in judgment analyzer |
| PDF generation | FPDF2 CPU | Hindi font subset loads once per process |

---

## 2. Throughput guidance

- **Single uvicorn worker:** suitable for pilot (< concurrent uploads tuned to CPU).
- **Production:** multiple workers behind reverse proxy; **avoid** shared SQLite write contention — migrate to PostgreSQL for concurrent uploads.

---

## 3. Storage growth

- Each audit folder retains PDF + JSON artefacts; plan GB/year based on scan volume.
-.rotate logs table (`logs`) periodically.

---

## 4. Optimisation backlog

- Cache Sarvam responses keyed by file hash (privacy trade-off).
- Async OCR queue (Redis/RQ) for burst uploads.
- Replace synchronous subprocess DOCX with dedicated microservice.

---

## 5. SLAs (example targets)

| Milestone | Pilot LAN |
|-----------|-----------|
| P95 audit (20-page scan) | < 3–6 min (vendor dependent) |
| API availability | Same as host |
