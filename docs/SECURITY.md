# IAS — Security model and hardening guide

---

## 1. Threat model (baseline OSS deployment)

| Threat | Mitigation (current) | Target hardening |
|--------|----------------------|------------------|
| Credential leak via git | `.env` gitignored; `.env.example` without secrets | Secret scanner in CI |
| Unauthenticated API abuse | Optional `IAS_REQUIRE_AUTH` + Bearer / JWT (`ias/auth.py`, `ias/middleware_security.py`) | mTLS / SSO gateway in front |
| Prompt injection via PDF text | System prompts constrain JSON / Hindi output | Sandboxed LLM; output validation |
| Malicious PDF | Python parsers; no JS execution | ClamAV; isolate converter workers |
| Path traversal upload | Store under controlled `storage/` paths | UUID-only filenames server-side |
| SQL injection | Parameterised queries via sqlite3 / SQLAlchemy | ORM-only policy |
| Oversized uploads | UI limit; add server `MaxUploadSize` | Reverse proxy body limits |

---

## 2. Data classification

Treat uploads as **sensitive law-enforcement material**:

- At rest: filesystem permissions + disk encryption (OS-level).
- In transit: TLS when exposed beyond localhost.
- Backups: encrypted volumes; access logging.

---

## 3. Secrets management

- Keys read only from environment (`ias/config.py`). Never log full keys.
- Rotate Sarvam + LLM keys on compromise; invalidate old logs containing payloads if prompts included PII.

---

## 4. AI safety and accountability

- AI outputs are labelled in UI (`AI✓`) and stored for audit.
- Human officer must approve wording sent externally.
- Avoid embedding raw witness PII in prompts beyond necessary excerpts; prefer chunked redaction in future iterations.

---

## 5. Signature artefacts

- `IAS_DIGITAL_SIGNATURE_PATH` must point to a **server-local** image file readable by the service account.
- PNG/JPG embed is **visual only**, not a cryptographic DSC.

---

## 6. Compliance checklist before production

- [ ] Authentication and RBAC (`IAS_REQUIRE_AUTH`, separate admin token for deletes)
- [ ] TLS termination and HSTS
- [ ] Central logging with redaction
- [ ] Backup and retention policy signed off
- [ ] DPIA / legal basis for automated processing
- [ ] Rate limiting and upload quotas (`IAS_RATE_LIMIT_POST_PER_MINUTE` + reverse proxy)
- [ ] Optional malware scan (`IAS_SCAN_COMMAND`) — verify in staging

See also [POSTGRESQL_MIGRATION.md](./POSTGRESQL_MIGRATION.md) for DB scale-out.
