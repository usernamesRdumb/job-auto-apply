import sqlite3
import json
import os
from datetime import datetime
from typing import Optional


class DatabaseManager:
    DB_PATH = None

    @classmethod
    def get_connection(cls) -> sqlite3.Connection:
        if cls.DB_PATH is None:
            from app.utils.paths import data_dir
            cls.DB_PATH = os.path.join(data_dir(), "job_applier.db")
        os.makedirs(os.path.dirname(cls.DB_PATH), exist_ok=True)
        conn = sqlite3.connect(cls.DB_PATH)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    @classmethod
    def init_db(cls):
        with cls.get_connection() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS search_criteria (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT,
                    keywords TEXT,
                    location TEXT,
                    remote_only INTEGER DEFAULT 0,
                    date_posted TEXT,
                    platforms TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS jobs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    platform TEXT,
                    platform_job_id TEXT,
                    title TEXT,
                    company TEXT,
                    location TEXT,
                    description TEXT,
                    salary TEXT,
                    posted_date TEXT,
                    apply_url TEXT,
                    match_score REAL DEFAULT 0.0,
                    status TEXT DEFAULT 'new'
                        CHECK(status IN ('new','reviewed','applied','skipped','failed')),
                    search_criteria_id INTEGER REFERENCES search_criteria(id),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS application_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id INTEGER REFERENCES jobs(id),
                    platform TEXT,
                    job_title TEXT,
                    company TEXT,
                    status TEXT CHECK(status IN ('success','failed','skipped')),
                    error_message TEXT,
                    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS resume_data (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT,
                    email TEXT,
                    phone TEXT,
                    skills TEXT,
                    experience TEXT,
                    education TEXT,
                    raw_text TEXT,
                    file_path TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    platform TEXT UNIQUE,
                    cookie_data TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );

                CREATE INDEX IF NOT EXISTS idx_jobs_criteria_status
                    ON jobs(search_criteria_id, status);
                CREATE INDEX IF NOT EXISTS idx_jobs_platform_id
                    ON jobs(platform, platform_job_id);
                CREATE INDEX IF NOT EXISTS idx_application_log_job
                    ON application_log(job_id);
            """)


def get_connection() -> sqlite3.Connection:
    return DatabaseManager.get_connection()


def init_db():
    DatabaseManager.init_db()


# ── search_criteria CRUD ────────────────────────────────────────────────

def save_criteria(data: dict) -> int:
    now = datetime.now().isoformat()
    with DatabaseManager.get_connection() as conn:
        cur = conn.execute("""
            INSERT INTO search_criteria (name, keywords, location, remote_only,
                                         date_posted, platforms, created_at,
                                         updated_at)
            VALUES (:name, :keywords, :location, :remote_only,
                    :date_posted, :platforms, :created_at, :updated_at)
        """, {
            "name": data.get("name"),
            "keywords": data.get("keywords"),
            "location": data.get("location"),
            "remote_only": int(data.get("remote_only", False)),
            "date_posted": data.get("date_posted"),
            "platforms": data.get("platforms"),
            "created_at": now,
            "updated_at": now,
        })
        return cur.lastrowid


def get_criteria(criteria_id: int) -> dict:
    with DatabaseManager.get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM search_criteria WHERE id = ?", (criteria_id,)
        ).fetchone()
        return dict(row) if row else None


def list_criteria() -> list[dict]:
    with DatabaseManager.get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM search_criteria ORDER BY created_at DESC"
        ).fetchall()
        return [dict(r) for r in rows]


def delete_criteria(criteria_id: int):
    with DatabaseManager.get_connection() as conn:
        conn.execute(
            "DELETE FROM search_criteria WHERE id = ?", (criteria_id,)
        )


# ── jobs CRUD ───────────────────────────────────────────────────────────

def save_job(job: dict) -> int:
    with DatabaseManager.get_connection() as conn:
        cur = conn.execute("""
            INSERT INTO jobs (platform, platform_job_id, title, company,
                              location, description, salary, posted_date,
                              apply_url, match_score, status,
                              search_criteria_id)
            VALUES (:platform, :platform_job_id, :title, :company,
                    :location, :description, :salary, :posted_date,
                    :apply_url, :match_score, :status, :search_criteria_id)
        """, {
            "platform": job.get("platform"),
            "platform_job_id": job.get("platform_job_id"),
            "title": job.get("title"),
            "company": job.get("company"),
            "location": job.get("location"),
            "description": job.get("description"),
            "salary": job.get("salary"),
            "posted_date": job.get("posted_date"),
            "apply_url": job.get("apply_url"),
            "match_score": job.get("match_score", 0.0),
            "status": job.get("status", "new"),
            "search_criteria_id": job.get("search_criteria_id"),
        })
        return cur.lastrowid


def save_jobs_batch(jobs: list[dict]) -> list[int]:
    ids = []
    with DatabaseManager.get_connection() as conn:
        for job in jobs:
            cur = conn.execute("""
                INSERT INTO jobs (platform, platform_job_id, title, company,
                                  location, description, salary, posted_date,
                                  apply_url, match_score, status,
                                  search_criteria_id)
                VALUES (:platform, :platform_job_id, :title, :company,
                        :location, :description, :salary, :posted_date,
                        :apply_url, :match_score, :status, :search_criteria_id)
            """, {
                "platform": job.get("platform"),
                "platform_job_id": job.get("platform_job_id"),
                "title": job.get("title"),
                "company": job.get("company"),
                "location": job.get("location"),
                "description": job.get("description"),
                "salary": job.get("salary"),
                "posted_date": job.get("posted_date"),
                "apply_url": job.get("apply_url"),
                "match_score": job.get("match_score", 0.0),
                "status": job.get("status", "new"),
                "search_criteria_id": job.get("search_criteria_id"),
            })
            ids.append(cur.lastrowid)
    return ids


def get_job(job_id: int) -> dict:
    with DatabaseManager.get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM jobs WHERE id = ?", (job_id,)
        ).fetchone()
        return dict(row) if row else None


def get_jobs_by_criteria(criteria_id: int,
                         status: str = None) -> list[dict]:
    with DatabaseManager.get_connection() as conn:
        if status:
            rows = conn.execute(
                "SELECT * FROM jobs WHERE search_criteria_id = ? AND status = ?"
                " ORDER BY created_at DESC",
                (criteria_id, status),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM jobs WHERE search_criteria_id = ?"
                " ORDER BY created_at DESC",
                (criteria_id,),
            ).fetchall()
        return [dict(r) for r in rows]


def get_pending_jobs(criteria_id: int) -> list[dict]:
    with DatabaseManager.get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM jobs WHERE search_criteria_id = ? AND status = 'new'"
            " ORDER BY match_score DESC",
            (criteria_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def update_job_status(job_id: int, status: str,
                      match_score: float = None):
    with DatabaseManager.get_connection() as conn:
        if match_score is not None:
            conn.execute(
                "UPDATE jobs SET status = ?, match_score = ? WHERE id = ?",
                (status, match_score, job_id),
            )
        else:
            conn.execute(
                "UPDATE jobs SET status = ? WHERE id = ?",
                (status, job_id),
            )


def search_jobs(query: str) -> list[dict]:
    with DatabaseManager.get_connection() as conn:
        like = f"%{query}%"
        rows = conn.execute("""
            SELECT * FROM jobs
            WHERE title LIKE ? OR company LIKE ? OR description LIKE ?
            ORDER BY created_at DESC
        """, (like, like, like)).fetchall()
        return [dict(r) for r in rows]


def delete_job(job_id: int):
    with DatabaseManager.get_connection() as conn:
        conn.execute("DELETE FROM jobs WHERE id = ?", (job_id,))


# ── application_log CRUD ────────────────────────────────────────────────

def log_application(entry: dict) -> int:
    with DatabaseManager.get_connection() as conn:
        cur = conn.execute("""
            INSERT INTO application_log (job_id, platform, job_title, company,
                                         status, error_message)
            VALUES (:job_id, :platform, :job_title, :company,
                    :status, :error_message)
        """, {
            "job_id": entry.get("job_id"),
            "platform": entry.get("platform"),
            "job_title": entry.get("job_title"),
            "company": entry.get("company"),
            "status": entry.get("status"),
            "error_message": entry.get("error_message"),
        })
        return cur.lastrowid


def get_application_log(limit: int = 100, offset: int = 0) -> list[dict]:
    with DatabaseManager.get_connection() as conn:
        rows = conn.execute("""
            SELECT * FROM application_log
            ORDER BY applied_at DESC
            LIMIT ? OFFSET ?
        """, (limit, offset)).fetchall()
        return [dict(r) for r in rows]


def get_logs_by_status(status: str) -> list[dict]:
    with DatabaseManager.get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM application_log WHERE status = ?"
            " ORDER BY applied_at DESC",
            (status,),
        ).fetchall()
        return [dict(r) for r in rows]


def get_application_stats() -> dict:
    with DatabaseManager.get_connection() as conn:
        row = conn.execute("""
            SELECT
                COUNT(*) AS total,
                COALESCE(SUM(CASE WHEN status = 'success' THEN 1 ELSE 0 END), 0) AS success,
                COALESCE(SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END), 0) AS failed,
                COALESCE(SUM(CASE WHEN status = 'skipped' THEN 1 ELSE 0 END), 0) AS skipped
            FROM application_log
        """).fetchone()
        return dict(row)


# ── resume_data CRUD ────────────────────────────────────────────────────

def save_resume(data: dict) -> int:
    now = datetime.now().isoformat()
    with DatabaseManager.get_connection() as conn:
        cur = conn.execute("""
            INSERT INTO resume_data (name, email, phone, skills, experience,
                                     education, raw_text, file_path,
                                     created_at, updated_at)
            VALUES (:name, :email, :phone, :skills, :experience,
                    :education, :raw_text, :file_path,
                    :created_at, :updated_at)
        """, {
            "name": data.get("name"),
            "email": data.get("email"),
            "phone": data.get("phone"),
            "skills": json.dumps(data.get("skills", []), ensure_ascii=False),
            "experience": json.dumps(data.get("experience", []), ensure_ascii=False),
            "education": json.dumps(data.get("education", []), ensure_ascii=False),
            "raw_text": data.get("raw_text"),
            "file_path": data.get("file_path"),
            "created_at": now,
            "updated_at": now,
        })
        return cur.lastrowid


def get_latest_resume() -> dict:
    with DatabaseManager.get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM resume_data ORDER BY created_at DESC LIMIT 1"
        ).fetchone()
        if row is None:
            return None
        result = dict(row)
        for field in ("skills", "experience", "education"):
            if result.get(field):
                try:
                    result[field] = json.loads(result[field])
                except (json.JSONDecodeError, TypeError):
                    pass
        return result


def get_resume(resume_id: int) -> dict:
    with DatabaseManager.get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM resume_data WHERE id = ?", (resume_id,)
        ).fetchone()
        if row is None:
            return None
        result = dict(row)
        for field in ("skills", "experience", "education"):
            if result.get(field):
                try:
                    result[field] = json.loads(result[field])
                except (json.JSONDecodeError, TypeError):
                    pass
        return result


# ── sessions CRUD ───────────────────────────────────────────────────────

def save_session(platform: str, cookie_data: str):
    with DatabaseManager.get_connection() as conn:
        conn.execute("""
            INSERT INTO sessions (platform, cookie_data)
            VALUES (?, ?)
            ON CONFLICT(platform) DO UPDATE SET cookie_data = excluded.cookie_data
        """, (platform, cookie_data))


def get_session(platform: str) -> str:
    with DatabaseManager.get_connection() as conn:
        row = conn.execute(
            "SELECT cookie_data FROM sessions WHERE platform = ?", (platform,)
        ).fetchone()
        return row["cookie_data"] if row else None


def delete_session(platform: str):
    with DatabaseManager.get_connection() as conn:
        conn.execute(
            "DELETE FROM sessions WHERE platform = ?", (platform,)
        )
