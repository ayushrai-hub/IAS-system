# IAS — Testing strategy

---

## 1. Test pyramid

| Layer | Scope | Tools |
|-------|-------|-------|
| Unit | `ias/sop_engine`, scoring in `ias/report.py`, JSON parsers | `pytest` |
| Integration | DB round-trip (`save_case`, `save_results`) | `pytest` + temp SQLite |
| API | OpenAPI contract smoke | `httpx` AsyncClient + `pytest` |
| E2E | Upload sample PDF (fixture) | Manual / Playwright (future) |

---

## 2. Critical scenarios

1. **Audit happy path** — text-native PDF completes with `case_id`.
2. **OCR fallback** — image-only PDF triggers Sarvam path or graceful degradation when key missing.
3. **AI pass** — stub LLM client returns JSON updating CANNOT_VERIFY rows.
4. **Official letter PDF** — POST with two check ids returns non-empty PDF bytes.
5. **Samiksha** — judgment fixture yields ≥1 failure OR explicit partial-analysis warning.
6. **Delete case** — cascades results removed.

---

## 3. Fixture strategy

- Store **non-sensitive** synthetic PDFs under `tests/fixtures/` (git-LFS optional).
- Never commit real FIR/judgment scans.

---

## 4. Running pytest locally

```bash
pip install -r requirements-dev.txt
pytest tests/ -v --tb=short
```

Optional HTML→PDF browser check (requires `playwright install chromium`):

```bash
RUN_PLAYWRIGHT_TESTS=1 pytest tests/test_playwright_optional.py -v
```

---

## 5. Regression gates

- Lint + `pytest` in CI (recommended addition).
- Verify Hindi font present in CI image or skip Hindi PDF assertions.

---

## 6. Manual checklist (release)

- [ ] `/api/health` OK
- [ ] Upload audit → dashboard renders
- [ ] Select checks → official PDF downloads
- [ ] Samiksha upload → failures list
- [ ] Rankings endpoints return JSON without 500
