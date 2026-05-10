import json, sqlite3, hashlib
from contextlib import contextmanager
from datetime import datetime
from typing import Optional
from .config import DB_PATH
from .models import CaseMetadata, CheckResult, AuditReport, SamikshaReport, SamikshaFailure, Base, Audit
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# SQLAlchemy setup for Audit model
engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Create all tables (including new Audit table)
Base.metadata.create_all(bind=engine)

@contextmanager
def _conn():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    try:
        yield c; c.commit()
    except:
        c.rollback(); raise
    finally:
        c.close()

def init_db():
    with _conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS cases(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_name TEXT, file_hash TEXT,
            phase TEXT, crime_type TEXT, fir_number TEXT,
            police_station TEXT, district TEXT, io_name TEXT,
            sections_invoked TEXT, accused_count INTEGER,
            victim_age INTEGER, is_minor_victim INTEGER DEFAULT 0,
            compliance_score REAL, confidence_score REAL,
            risk TEXT, insufficient_data INTEGER DEFAULT 0,
            ocr_used INTEGER DEFAULT 0, created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS results(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            case_id INTEGER NOT NULL,
            check_id TEXT, sop_number INTEGER, grp TEXT,
            title_hi TEXT, title_en TEXT, severity TEXT,
            outcome TEXT, reason_hi TEXT,
            evidence_snippet TEXT, suggestion_hi TEXT,
            ai_reviewed INTEGER DEFAULT 0,
            court_locked INTEGER DEFAULT 0,
            confidence INTEGER DEFAULT 100,
            created_at TEXT,
            FOREIGN KEY(case_id) REFERENCES cases(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS audits(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            original_filename TEXT,
            stored_filename TEXT,
            audit_folder TEXT,
            upload_time TEXT,
            status TEXT DEFAULT 'processing',
            ocr_quality TEXT DEFAULT 'unknown',
            ocr_quality_score REAL DEFAULT 0.0,
            ocr_warning TEXT,
            partial_analysis INTEGER DEFAULT 0,
            is_scanned INTEGER DEFAULT 0,
            extracted_text_length INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS samiksha_cases(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            case_id_court TEXT, fir_number TEXT,
            police_station TEXT, district TEXT, area TEXT,
            io_name TEXT,
            verdict TEXT, judgment_date TEXT,
            draft_mail_hi TEXT, draft_mail_en TEXT,
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS samiksha_failures(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            samiksha_id INTEGER NOT NULL,
            code TEXT, severity TEXT, title_hi TEXT,
            description_hi TEXT, court_statement TEXT,
            FOREIGN KEY(samiksha_id) REFERENCES samiksha_cases(id)
        );
        CREATE TABLE IF NOT EXISTS samiksha_patterns(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pattern_id TEXT UNIQUE,
            pattern_type TEXT, description TEXT,
            occurrence_count INTEGER DEFAULT 1,
            district TEXT, police_station TEXT,
            first_seen TEXT, last_seen TEXT
        );
        CREATE TABLE IF NOT EXISTS logs(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            case_id INTEGER, node TEXT, status TEXT,
            detail TEXT, time_taken REAL, created_at TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_results_case ON results(case_id);
        CREATE INDEX IF NOT EXISTS idx_results_outcome ON results(outcome);
        CREATE INDEX IF NOT EXISTS idx_cases_district ON cases(district);
        """)
        # Migration: add missing columns to existing audits table if needed
        cols = [r[1] for r in c.execute("PRAGMA table_info(audits)").fetchall()]
        _add_col_if_missing(c, "audits", "ocr_quality_score", "REAL DEFAULT 0.0", cols)
        _add_col_if_missing(c, "audits", "ocr_warning", "TEXT", cols)
        _add_col_if_missing(c, "audits", "partial_analysis", "INTEGER DEFAULT 0", cols)
        _add_col_if_missing(c, "audits", "is_scanned", "INTEGER DEFAULT 0", cols)
        _add_col_if_missing(c, "audits", "extracted_text_length", "INTEGER DEFAULT 0", cols)
        _add_col_if_missing(c, "audits", "audit_folder", "TEXT", cols)
        _add_col_if_missing(c, "audits", "upload_time", "TEXT", cols)
        _add_col_if_missing(c, "audits", "ocr_quality", "TEXT DEFAULT 'unknown'", cols)
        sc_cols = [r[1] for r in c.execute("PRAGMA table_info(samiksha_cases)").fetchall()]
        _add_col_if_missing(c, "samiksha_cases", "area", "TEXT", sc_cols)
        _add_col_if_missing(c, "samiksha_cases", "cnr", "TEXT", sc_cols)
        _add_col_if_missing(c, "samiksha_cases", "court_name", "TEXT", sc_cols)
        _add_col_if_missing(c, "samiksha_cases", "judge_name", "TEXT", sc_cols)
        _add_col_if_missing(c, "samiksha_cases", "accused_name", "TEXT", sc_cols)
        _add_col_if_missing(c, "samiksha_cases", "risk_band", "TEXT", sc_cols)

        sf_cols = [r[1] for r in c.execute("PRAGMA table_info(samiksha_failures)").fetchall()]
        _add_col_if_missing(c, "samiksha_failures", "title_en", "TEXT", sf_cols)
        _add_col_if_missing(c, "samiksha_failures", "category", "TEXT", sf_cols)
        _add_col_if_missing(c, "samiksha_failures", "court_paragraph_ref", "TEXT", sf_cols)
        _add_col_if_missing(c, "samiksha_failures", "court_quote_hint", "TEXT", sf_cols)
        _add_col_if_missing(c, "samiksha_failures", "responsible_actor", "TEXT", sf_cols)
        _add_col_if_missing(c, "samiksha_failures", "suggestion_hi", "TEXT", sf_cols)
        _add_col_if_missing(c, "samiksha_failures", "include_in_report", "INTEGER DEFAULT 1", sf_cols)

def _add_col_if_missing(c, table: str, col: str, col_def: str, existing_cols: list[str]):
    """Add column to table if it doesn't exist (SQLite migration helper)."""
    if col not in existing_cols:
        try:
            c.execute(f"ALTER TABLE {table} ADD COLUMN {col} {col_def}")
            log_action("db", "MIGRATE", f"Added column {table}.{col}")
        except Exception as e:
            log_action("db", "WARN", f"Migration {table}.{col}: {e}")

def log_action(node:str, status:str, detail:str="", case_id:Optional[int]=None, time_taken:float=0.0):
    with _conn() as c:
        c.execute("INSERT INTO logs(case_id,node,status,detail,time_taken,created_at) VALUES(?,?,?,?,?,?)",
                  (case_id, node, status, detail[:500], time_taken, datetime.now().isoformat()))

def save_case(metadata:CaseMetadata, file_name:str, file_hash:str) -> int:
    with _conn() as c:
        cur = c.execute("""INSERT INTO cases(file_name,file_hash,phase,crime_type,fir_number,
            police_station,district,io_name,sections_invoked,accused_count,
            victim_age,is_minor_victim,created_at)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (file_name, file_hash, metadata.phase, metadata.crime_type,
             metadata.fir_number, metadata.police_station, metadata.district,
             metadata.io_name, json.dumps(metadata.sections_invoked),
             metadata.accused_count, metadata.victim_age,
             1 if metadata.is_minor_victim else 0,
             datetime.now().isoformat()))
        return cur.lastrowid

def update_case_score(case_id:int, score:float, confidence:float, risk:str, insuff:bool, ocr_used:bool):
    with _conn() as c:
        c.execute("""UPDATE cases SET compliance_score=?,confidence_score=?,risk=?,
            insufficient_data=?,ocr_used=? WHERE id=?""",
            (score, confidence, risk, 1 if insuff else 0, 1 if ocr_used else 0, case_id))

def save_results(case_id:int, results:list[CheckResult]):
    if not results: return
    now = datetime.now().isoformat()
    with _conn() as c:
        c.executemany("""INSERT INTO results(case_id,check_id,sop_number,grp,title_hi,title_en,
            severity,outcome,reason_hi,evidence_snippet,suggestion_hi,
            ai_reviewed,court_locked,confidence,created_at)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            [(case_id,r.check_id,r.sop_number,r.group,r.title_hi,r.title_en,
              r.severity,r.outcome,r.reason_hi,r.evidence_snippet,r.suggestion_hi,
              1 if r.ai_reviewed else 0, 1 if r.court_locked else 0,
              r.confidence, now) for r in results])

def get_case(case_id:int) -> Optional[dict]:
    with _conn() as c:
        row = c.execute("SELECT * FROM cases WHERE id=?", (case_id,)).fetchone()
        return dict(row) if row else None

def get_results_for_case(case_id:int) -> list[dict]:
    with _conn() as c:
        rows = c.execute("SELECT * FROM results WHERE case_id=? ORDER BY sop_number", (case_id,)).fetchall()
        return [dict(r) for r in rows]

def list_cases(limit:int=50) -> list[dict]:
    with _conn() as c:
        rows = c.execute("SELECT * FROM cases ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

def delete_case(case_id: int) -> bool:
    """Remove case row; results CASCADE delete (SQLite FK)."""
    with _conn() as c:
        cur = c.execute("DELETE FROM cases WHERE id=?", (case_id,))
        return cur.rowcount > 0

def save_samiksha(report:SamikshaReport) -> int:
    now = datetime.now().isoformat()
    with _conn() as c:
        cur = c.execute(
            """INSERT INTO samiksha_cases(case_id_court,fir_number,
            police_station,district,area,io_name,verdict,judgment_date,
            cnr,court_name,judge_name,accused_name,risk_band,
            draft_mail_hi,draft_mail_en,created_at)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                report.case_id_court,
                report.fir_number,
                report.police_station,
                report.district,
                report.area,
                report.io_name,
                report.verdict,
                report.judgment_date,
                report.cnr,
                report.court_name,
                report.judge_name,
                report.accused_name,
                report.risk_band,
                report.draft_mail_hi,
                report.draft_mail_en,
                now,
            ),
        )
        sid = cur.lastrowid
        if report.failures:
            c.executemany(
                """INSERT INTO samiksha_failures(samiksha_id,code,severity,
                title_hi,title_en,description_hi,court_statement,category,
                court_paragraph_ref,court_quote_hint,responsible_actor,suggestion_hi,
                include_in_report)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                [
                    (
                        sid,
                        f.code,
                        f.severity,
                        f.title_hi,
                        f.title_en,
                        f.description_hi,
                        f.court_statement,
                        f.category,
                        f.court_paragraph_ref,
                        f.court_quote_hint,
                        f.responsible_actor,
                        f.suggestion_hi or "",
                        1 if f.include_in_report else 0,
                    )
                    for f in report.failures
                ],
            )
        # update patterns
        for f in report.failures:
            pid = f"pat_{f.code}_{report.district or 'unknown'}"
            existing = c.execute("SELECT id,occurrence_count FROM samiksha_patterns WHERE pattern_id=?", (pid,)).fetchone()
            if existing:
                c.execute("UPDATE samiksha_patterns SET occurrence_count=occurrence_count+1,last_seen=? WHERE pattern_id=?",
                          (now, pid))
            else:
                c.execute("""INSERT INTO samiksha_patterns(pattern_id,pattern_type,description,
                    occurrence_count,district,police_station,first_seen,last_seen)
                    VALUES(?,?,?,1,?,?,?,?)""",
                    (pid, f.severity, f.title_hi, report.district,
                     report.police_station, now, now))
        return sid

def list_samiksha(limit:int=50) -> list[dict]:
    with _conn() as c:
        rows = c.execute(
            """
            SELECT sc.*,
              (SELECT COUNT(*) FROM samiksha_failures sf WHERE sf.samiksha_id = sc.id) AS failures_count
            FROM samiksha_cases sc
            ORDER BY sc.created_at DESC LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]

def get_samiksha(sid:int) -> Optional[dict]:
    with _conn() as c:
        row = c.execute("SELECT * FROM samiksha_cases WHERE id=?", (sid,)).fetchone()
        if not row: return None
        d = dict(row)
        fails = c.execute("SELECT * FROM samiksha_failures WHERE samiksha_id=?", (sid,)).fetchall()
        d["failures"] = [dict(f) for f in fails]
        return d

def get_patterns(min_count:int=2) -> list[dict]:
    with _conn() as c:
        rows = c.execute("""SELECT * FROM samiksha_patterns WHERE occurrence_count>=?
            ORDER BY occurrence_count DESC""", (min_count,)).fetchall()
        return [dict(r) for r in rows]


def get_samiksha_failure_patterns_grouped() -> dict:
    """
    Aggregate failure_code frequencies across Samiksha rows, grouped by category.
    Used for pattern dashboard (P1).
    """
    with _conn() as c:
        rows = c.execute(
            """
            SELECT COALESCE(NULLIF(TRIM(category), ''), 'Unknown') AS category,
                   TRIM(code) AS code,
                   COUNT(*) AS cnt
            FROM samiksha_failures
            GROUP BY category, code
            ORDER BY cnt DESC
            """
        ).fetchall()
    by_cat: dict[str, list[dict]] = {}
    for r in rows:
        d = dict(r)
        cat = d["category"]
        by_cat.setdefault(cat, []).append({"code": d["code"], "count": d["cnt"]})
    return {"by_category": by_cat, "rows": [dict(x) for x in rows]}


def delete_samiksha(sid: int) -> bool:
    """Remove Samiksha case and its failure rows."""
    with _conn() as c:
        c.execute("DELETE FROM samiksha_failures WHERE samiksha_id=?", (sid,))
        cur = c.execute("DELETE FROM samiksha_cases WHERE id=?", (sid,))
        return cur.rowcount > 0

def get_district_ranking() -> list[dict]:
    with _conn() as c:
        rows = c.execute("""SELECT district,
            COUNT(DISTINCT id) AS total_cases,
            SUM(CASE WHEN risk='RED' THEN 1 ELSE 0 END) AS red_cases,
            ROUND(AVG(compliance_score),1) AS avg_score
            FROM cases WHERE district IS NOT NULL AND district!=''
            GROUP BY district ORDER BY avg_score ASC""").fetchall()
        return [dict(r) for r in rows]

def get_officer_ranking(min_cases:int=3) -> list[dict]:
    with _conn() as c:
        rows = c.execute("""SELECT io_name, district,
            COUNT(DISTINCT id) AS total_cases,
            ROUND(AVG(compliance_score),1) AS avg_score,
            SUM(CASE WHEN risk='RED' THEN 1 ELSE 0 END) AS red_cases
            FROM cases WHERE io_name IS NOT NULL AND io_name!=''
            GROUP BY io_name HAVING total_cases>=?
            ORDER BY avg_score ASC""", (min_cases,)).fetchall()
        return [dict(r) for r in rows]

def get_samiksha_station_ranking(limit:int=40) -> list[dict]:
    """Aggregate Samiksha failure rows by station/district/IO for longitudinal review."""
    with _conn() as c:
        rows = c.execute(
            """
            SELECT COALESCE(NULLIF(TRIM(sc.police_station),''),'—') AS police_station,
                   COALESCE(NULLIF(TRIM(sc.district),''),'—') AS district,
                   COALESCE(NULLIF(TRIM(sc.area),''),'—') AS area,
                   COALESCE(NULLIF(TRIM(sc.io_name),''),'—') AS io_name,
                   COUNT(DISTINCT sc.id) AS report_count,
                   COUNT(sf.id) AS failure_rows,
                   SUM(CASE WHEN sf.severity='critical' THEN 1 ELSE 0 END) AS critical_failures
            FROM samiksha_cases sc
            LEFT JOIN samiksha_failures sf ON sf.samiksha_id = sc.id
            GROUP BY sc.police_station, sc.district, sc.area, sc.io_name
            HAVING COUNT(sf.id) > 0
            ORDER BY failure_rows DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]

def reset_db():
    with _conn() as c:
        c.executescript("""
            DROP TABLE IF EXISTS results;
            DROP TABLE IF EXISTS samiksha_failures;
            DROP TABLE IF EXISTS samiksha_patterns;
            DROP TABLE IF EXISTS samiksha_cases;
            DROP TABLE IF EXISTS logs;
            DROP TABLE IF EXISTS cases;
        """)
    init_db()