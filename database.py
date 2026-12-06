"""SQLite persistence for the AI Study Planner."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
from typing import Iterator

DB_PATH = Path(__file__).with_name("study_planner.db")


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except sqlite3.Error:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS subjects (
          id INTEGER PRIMARY KEY, name TEXT NOT NULL COLLATE NOCASE UNIQUE,
          difficulty TEXT NOT NULL CHECK(difficulty IN ('Easy','Medium','Hard')),
          exam_date TEXT NOT NULL, estimated_hours REAL NOT NULL CHECK(estimated_hours > 0),
          priority INTEGER NOT NULL CHECK(priority BETWEEN 1 AND 5), created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS sessions (
          id INTEGER PRIMARY KEY, subject_id INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
          session_date TEXT NOT NULL, duration REAL NOT NULL CHECK(duration > 0),
          status TEXT NOT NULL DEFAULT 'Planned' CHECK(status IN ('Planned','Completed')),
          actual_hours REAL NOT NULL DEFAULT 0 CHECK(actual_hours >= 0), created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_sessions_date ON sessions(session_date);
        CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        INSERT OR IGNORE INTO settings(key,value) VALUES ('daily_hours','3'),('planning_days','14');
        """)


def get_setting(key: str, default: str) -> str:
    with connect() as db:
        row = db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default


def save_settings(daily_hours: float, planning_days: int) -> None:
    with connect() as db:
        db.executemany("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                       [("daily_hours", str(daily_hours)), ("planning_days", str(planning_days))])


def list_subjects():
    with connect() as db:
        return db.execute("SELECT * FROM subjects ORDER BY exam_date, priority DESC, name").fetchall()


def add_subject(name: str, difficulty: str, exam_date: date, hours: float, priority: int) -> None:
    with connect() as db:
        db.execute("INSERT INTO subjects(name,difficulty,exam_date,estimated_hours,priority) VALUES(?,?,?,?,?)",
                   (name.strip(), difficulty, exam_date.isoformat(), hours, priority))


def update_subject(subject_id: int, name: str, difficulty: str, exam_date: date, hours: float, priority: int) -> None:
    with connect() as db:
        db.execute("UPDATE subjects SET name=?,difficulty=?,exam_date=?,estimated_hours=?,priority=? WHERE id=?",
                   (name.strip(), difficulty, exam_date.isoformat(), hours, priority, subject_id))


def delete_subject(subject_id: int) -> None:
    with connect() as db:
        db.execute("DELETE FROM subjects WHERE id=?", (subject_id,))


def list_sessions(start: date | None = None, end: date | None = None):
    sql = "SELECT s.*, u.name AS subject FROM sessions s JOIN subjects u ON u.id=s.subject_id"
    params: list[str] = []
    if start and end:
        sql += " WHERE s.session_date BETWEEN ? AND ?"
        params = [start.isoformat(), end.isoformat()]
    sql += " ORDER BY s.session_date, s.id"
    with connect() as db:
        return db.execute(sql, params).fetchall()


def replace_future_sessions(start: date, end: date, planned: list[tuple[int, date, float]]) -> None:
    with connect() as db:
        db.execute("DELETE FROM sessions WHERE status='Planned' AND session_date BETWEEN ? AND ?", (start.isoformat(), end.isoformat()))
        db.executemany("INSERT INTO sessions(subject_id,session_date,duration) VALUES(?,?,?)",
                       [(sid, day.isoformat(), hours) for sid, day, hours in planned])


def update_session(session_id: int, completed: bool, actual_hours: float) -> None:
    with connect() as db:
        db.execute("UPDATE sessions SET status=?,actual_hours=? WHERE id=?",
                   ("Completed" if completed else "Planned", actual_hours if completed else 0, session_id))


def seed_demo_if_empty() -> bool:
    """Insert clearly labelled sample records only into a genuinely empty database."""
    if list_subjects():
        return False
    today = date.today()
    samples = [
        ("Demo · Data Structures", "Hard", today + timedelta(days=9), 12.0, 5),
        ("Demo · Linear Algebra", "Medium", today + timedelta(days=16), 9.0, 4),
        ("Demo · Academic Writing", "Easy", today + timedelta(days=23), 6.0, 2),
    ]
    with connect() as db:
        db.executemany("INSERT INTO subjects(name,difficulty,exam_date,estimated_hours,priority) VALUES(?,?,?,?,?)", samples)
    return True
