"""Async-friendly SQLite database connection and schema manager."""

from __future__ import annotations

import asyncio
import sqlite3
from pathlib import Path
from typing import Any, Callable, TypeVar

T = TypeVar("T")

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    user_id          INTEGER PRIMARY KEY,
    username         TEXT,
    full_name        TEXT NOT NULL DEFAULT '',
    role             TEXT NOT NULL DEFAULT 'student' CHECK (role IN ('student', 'teacher')),
    exam_date        TEXT,          -- YYYY-MM-DD
    reminder_time    TEXT NOT NULL DEFAULT '20:00',
    reminder_enabled INTEGER NOT NULL DEFAULT 0,
    last_reminded_on TEXT,          -- YYYY-MM-DD in bot timezone
    created_at       TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at       TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS subjects (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    slug        TEXT NOT NULL UNIQUE,
    name        TEXT NOT NULL UNIQUE,
    emoji       TEXT NOT NULL DEFAULT '📘',
    description TEXT NOT NULL DEFAULT '',
    sort_order  INTEGER NOT NULL DEFAULT 0,
    is_active   INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS topics (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id       INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
    title            TEXT NOT NULL,
    description      TEXT NOT NULL DEFAULT '',
    difficulty_level TEXT NOT NULL DEFAULT 'O''rta',
    sort_order       INTEGER NOT NULL DEFAULT 0,
    UNIQUE(subject_id, title)
);

CREATE TABLE IF NOT EXISTS votes (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    topic_id   INTEGER NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
    status     TEXT NOT NULL CHECK (status IN ('hard', 'medium', 'easy', 'learned')),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(user_id, topic_id)
);

CREATE TABLE IF NOT EXISTS vote_events (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    topic_id   INTEGER NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
    status     TEXT NOT NULL CHECK (status IN ('hard', 'medium', 'easy', 'learned')),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS materials (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    topic_id         INTEGER NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
    title            TEXT NOT NULL,
    material_type    TEXT NOT NULL DEFAULT 'textbook'
                     CHECK (material_type IN ('textbook', 'pdf', 'link', 'video', 'plan')),
    url              TEXT NOT NULL DEFAULT '',
    telegram_file_id TEXT NOT NULL DEFAULT '',
    pages_hint       TEXT NOT NULL DEFAULT '',
    description      TEXT NOT NULL DEFAULT '',
    added_by         INTEGER,
    created_at       TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS study_plans (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    topic_id   INTEGER NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
    is_done    INTEGER NOT NULL DEFAULT 0,
    note       TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(user_id, topic_id)
);

CREATE INDEX IF NOT EXISTS idx_topics_subject ON topics(subject_id, sort_order);
CREATE INDEX IF NOT EXISTS idx_votes_topic_status ON votes(topic_id, status);
CREATE INDEX IF NOT EXISTS idx_votes_user ON votes(user_id);
CREATE INDEX IF NOT EXISTS idx_vote_events_created ON vote_events(created_at, status);
CREATE INDEX IF NOT EXISTS idx_materials_topic ON materials(topic_id);
CREATE INDEX IF NOT EXISTS idx_study_plans_user ON study_plans(user_id);
"""


class Database:
    """Thread-safe serialized async wrapper over standard sqlite3."""

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self._conn: sqlite3.Connection | None = None
        self._lock = asyncio.Lock()

    def connect_sync(self) -> sqlite3.Connection:
        """Open SQLite connection synchronously (useful for setup or tests)."""
        if self._conn is not None:
            return self._conn
        if str(self.path) != ":memory:":
            self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA foreign_keys = ON;")
        self._conn = conn
        return conn

    async def init(self) -> None:
        """Initialize connection and ensure all tables exist."""
        async with self._lock:
            def _init() -> None:
                conn = self.connect_sync()
                conn.executescript(SCHEMA_SQL)
                conn.commit()

            await asyncio.to_thread(_init)

    async def close(self) -> None:
        """Close underlying SQLite connection safely."""
        async with self._lock:
            if self._conn is not None:
                conn = self._conn
                self._conn = None
                await asyncio.to_thread(conn.close)

    async def run(self, fn: Callable[[sqlite3.Connection], T]) -> T:
        """Run a database transaction callback sequentially on a worker thread."""
        async with self._lock:
            def _exec() -> T:
                conn = self.connect_sync()
                try:
                    result = fn(conn)
                    conn.commit()
                    return result
                except Exception:
                    conn.rollback()
                    raise

            return await asyncio.to_thread(_exec)

    async def fetch_all(self, query: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        """Execute a SELECT query and return list of dicts."""
        def _op(conn: sqlite3.Connection) -> list[dict[str, Any]]:
            cur = conn.execute(query, params)
            return [dict(row) for row in cur.fetchall()]

        return await self.run(_op)

    async def fetch_one(self, query: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        """Execute a SELECT query and return a single dict or None."""
        def _op(conn: sqlite3.Connection) -> dict[str, Any] | None:
            cur = conn.execute(query, params)
            row = cur.fetchone()
            return dict(row) if row is not None else None

        return await self.run(_op)

    async def execute(self, query: str, params: tuple[Any, ...] = ()) -> int:
        """Execute INSERT/UPDATE/DELETE and return lastrowid or rowcount."""
        def _op(conn: sqlite3.Connection) -> int:
            cur = conn.execute(query, params)
            return cur.lastrowid if cur.lastrowid else cur.rowcount

        return await self.run(_op)
