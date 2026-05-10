# PostgreSQL migration playbook (IAS)

SQLite is fine for single-host pilots. Use PostgreSQL when you need concurrent writes, replication, or managed backups.

---

## 1. Why migrate

- Multiple uvicorn workers writing simultaneously → SQLite lock contention.
- Central RDS / Cloud SQL for HA and snapshots.
- Row-level security (optional) for multi-tenant separation later.

---

## 2. Schema mapping

| SQLite table | Notes |
|--------------|------|
| `cases`, `results` | Integer PKs; FK `results.case_id → cases.id` |
| `audits` | SQLAlchemy `Audit` model |
| `samiksha_*`, `samiksha_patterns`, `logs` | Plain DDL in `db.init_db` |

Recreate the same DDL on Postgres (types: `INTEGER`, `TEXT`, `REAL`, `TIMESTAMP` → `TIMESTAMPTZ` optional).

---

## 3. Connection string

Replace SQLAlchemy engine in `ias/db.py`:

```python
from sqlalchemy import create_engine
engine = create_engine(os.getenv("DATABASE_URL"), pool_pre_ping=True)
```

Example:

```bash
DATABASE_URL=postgresql+psycopg2://ias:secret@localhost:5432/ias
```

Add driver: `pip install psycopg2-binary`.

Keep raw `sqlite3` usage in `_conn()` helpers either:

- Migrated to SQLAlchemy Core sessions for all paths, **or**
- Second connection pool using `psycopg2` with duplicated queries (not recommended long-term).

**Recommendation:** gradually route `list_cases`, `save_case`, etc. through SQLAlchemy so one `DATABASE_URL` suffices.

---

## 4. Migration steps (outline)

1. Export SQLite data (`sqlite3 ias.db .dump`) or Python CSV export for critical tables.
2. Apply DDL on Postgres (Flyway / Alembic / hand script).
3. Import rows preserving `id` sequences (`SETVAL` on sequences after bulk load).
4. Point `DATABASE_URL` at Postgres; restart app.
5. Verify `/api/cases`, `/api/samiksha`, uploads end-to-end.

---

## 5. Filesystem

`storage/` remains on disk or moves to object storage (S3-compatible); DB only stores paths/metadata.

---

## 6. Rollback

Keep SQLite snapshot and previous `DATABASE_URL` until parallel verification completes.
