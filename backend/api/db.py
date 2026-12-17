
"""SQLite storage for users and analysis history (standard library only)."""

import os
import sqlite3
from contextlib import contextmanager

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def data_dir():
    # Vercel's application directory is read-only.
    # /tmp is writable, but its contents are temporary.
    if os.environ.get("CODEGUARD_DATA_DIR"):
        path = os.environ["CODEGUARD_DATA_DIR"]
    elif os.environ.get("VERCEL"):
        path = "/tmp/codeguard-data"
    else:
        path = os.path.join(BACKEND_DIR, "data")

    os.makedirs(path, exist_ok=True)
    return path


def db_path():
    return os.path.join(data_dir(), "codeguard.db")


@contextmanager
def connect():
    """Open a connection, commit on success, roll back on error, always close."""
    conn = sqlite3.connect(db_path(), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    with connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                username      TEXT NOT NULL UNIQUE COLLATE NOCASE,
                email         TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                created_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
            );
            CREATE TABLE IF NOT EXISTS analyses (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                filename    TEXT,
                code        TEXT NOT NULL,
                status      TEXT NOT NULL,
                message     TEXT,
                report_json TEXT NOT NULL,
                created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
            );
            CREATE INDEX IF NOT EXISTS idx_analyses_user
                ON analyses(user_id, created_at DESC);
            """
        )
