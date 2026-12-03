"""Database repository operations for users, subjects, topics, votes, materials, and study plans."""

from __future__ import annotations

import sqlite3
from typing import Any

from bot.db.database import Database

VALID_VOTE_STATUSES = ("hard", "medium", "easy", "learned")
VALID_ROLES = ("student", "teacher")
VALID_MATERIAL_TYPES = ("textbook", "pdf", "link", "video", "plan")


class Repository:
    """High-level async data access methods for MilliyTest Bot."""

    def __init__(self, db: Database) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # Users & Roles & Reminders
    # ------------------------------------------------------------------

    async def upsert_user(
        self,
        user_id: int,
        username: str | None,
        full_name: str,
        default_reminder_time: str = "20:00",
    ) -> dict[str, Any]:
        """Insert a new user or update profile info on existing user."""
        uname = (username or "").strip().lstrip("@") or None
        fname = (full_name or "Foydalanuvchi").strip()

        def _op(conn: sqlite3.Connection) -> dict[str, Any]:
            conn.execute(
                """
                INSERT INTO users (user_id, username, full_name, reminder_time)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    username = excluded.username,
                    full_name = excluded.full_name,
                    updated_at = datetime('now')
                """,
                (user_id, uname, fname, default_reminder_time),
            )
            row = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
            return dict(row)

        return await self.db.run(_op)

    async def get_user(self, user_id: int) -> dict[str, Any] | None:
        """Fetch user profile row by Telegram user_id."""
        return await self.db.fetch_one("SELECT * FROM users WHERE user_id = ?", (user_id,))

    async def set_user_role(self, user_id: int, role: str) -> None:
        """Switch user role between 'student' and 'teacher'."""
        if role not in VALID_ROLES:
            raise ValueError(f"Noto'g'ri rol: {role}")
        await self.db.execute(
            "UPDATE users SET role = ?, updated_at = datetime('now') WHERE user_id = ?",
            (role, user_id),
        )

    async def set_exam_date(self, user_id: int, exam_date: str | None) -> None:
        """Save user's target exam date (YYYY-MM-DD) or clear it."""
        await self.db.execute(
            "UPDATE users SET exam_date = ?, updated_at = datetime('now') WHERE user_id = ?",
            (exam_date, user_id),
        )

    async def set_reminder(
        self,
        user_id: int,
        *,
        enabled: bool | None = None,
        reminder_time: str | None = None,
    ) -> dict[str, Any] | None:
        """Enable/disable daily reminder and/or update HH:MM time."""
        def _op(conn: sqlite3.Connection) -> dict[str, Any] | None:
            if enabled is not None and reminder_time is not None:
                conn.execute(
                    """
                    UPDATE users
                    SET reminder_enabled = ?, reminder_time = ?, updated_at = datetime('now')
                    WHERE user_id = ?
                    """,
                    (1 if enabled else 0, reminder_time, user_id),
                )
            elif enabled is not None:
                conn.execute(
                    "UPDATE users SET reminder_enabled = ?, updated_at = datetime('now') WHERE user_id = ?",
                    (1 if enabled else 0, user_id),
                )
            elif reminder_time is not None:
                conn.execute(
                    "UPDATE users SET reminder_time = ?, updated_at = datetime('now') WHERE user_id = ?",
                    (reminder_time, user_id),
                )
            row = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
            return dict(row) if row is not None else None

        return await self.db.run(_op)

    async def get_due_reminder_users(self, current_hhmm: str, today_iso: str) -> list[dict[str, Any]]:
        """Return users whose reminder is due right now and hasn't been sent today."""
        return await self.db.fetch_all(
            """
            SELECT * FROM users
            WHERE reminder_enabled = 1
              AND reminder_time = ?
              AND (last_reminded_on IS NULL OR last_reminded_on != ?)
            """,
            (current_hhmm, today_iso),
        )

    async def mark_reminded(self, user_id: int, today_iso: str) -> None:
        """Record that daily reminder has been sent for today_iso."""
        await self.db.execute(
            "UPDATE users SET last_reminded_on = ?, updated_at = datetime('now') WHERE user_id = ?",
            (today_iso, user_id),
        )

    async def get_platform_counts(self) -> dict[str, int]:
        """Return high-level totals for users, subjects, topics, votes, materials."""
        row = await self.db.fetch_one(
            """
            SELECT
                (SELECT COUNT(*) FROM users) AS users_count,
                (SELECT COUNT(*) FROM users WHERE role = 'teacher') AS teachers_count,
                (SELECT COUNT(*) FROM subjects WHERE is_active = 1) AS subjects_count,
                (SELECT COUNT(*) FROM topics) AS topics_count,
                (SELECT COUNT(*) FROM votes) AS votes_count,
                (SELECT COUNT(*) FROM votes WHERE status = 'hard') AS hard_votes_count,
                (SELECT COUNT(*) FROM materials) AS materials_count
            """
        )
        return row or {
            "users_count": 0,
            "teachers_count": 0,
            "subjects_count": 0,
            "topics_count": 0,
            "votes_count": 0,
            "hard_votes_count": 0,
            "materials_count": 0,
        }

    # ------------------------------------------------------------------
    # Subjects & Topics
    # ------------------------------------------------------------------

    async def list_subjects(self, *, only_active: bool = True) -> list[dict[str, Any]]:
        """List subjects along with topic counts and total votes."""
        where = "WHERE s.is_active = 1" if only_active else ""
        return await self.db.fetch_all(
            f"""
            SELECT
                s.*,
                COUNT(DISTINCT t.id) AS topic_count,
                COUNT(DISTINCT v.id) AS total_votes,
                SUM(CASE WHEN v.status = 'hard' THEN 1 ELSE 0 END) AS hard_votes
            FROM subjects s
            LEFT JOIN topics t ON t.subject_id = s.id
            LEFT JOIN votes v ON v.topic_id = t.id
            {where}
            GROUP BY s.id
            ORDER BY s.sort_order ASC, s.id ASC
            """
        )

    async def get_subject(self, subject_id: int) -> dict[str, Any] | None:
        """Fetch a subject by id."""
        return await self.db.fetch_one("SELECT * FROM subjects WHERE id = ?", (subject_id,))

    async def create_subject(
        self,
        name: str,
        emoji: str = "📘",
        description: str = "",
    ) -> dict[str, Any]:
        """Create a new subject with unique slug."""
        clean_name = name.strip()
        base_slug = "".join(ch.lower() if ch.isalnum() else "-" for ch in clean_name).strip("-") or "fan"

        def _op(conn: sqlite3.Connection) -> dict[str, Any]:
            slug = base_slug
            suffix = 1
            while conn.execute("SELECT 1 FROM subjects WHERE slug = ?", (slug,)).fetchone():
                suffix += 1
                slug = f"{base_slug}-{suffix}"
            max_order = conn.execute("SELECT COALESCE(MAX(sort_order), 0) FROM subjects").fetchone()[0]
            cur = conn.execute(
                """
                INSERT INTO subjects (slug, name, emoji, description, sort_order)
                VALUES (?, ?, ?, ?, ?)
                """,
                (slug, clean_name, emoji.strip() or "📘", description.strip(), int(max_order) + 1),
            )
            row = conn.execute("SELECT * FROM subjects WHERE id = ?", (cur.lastrowid,)).fetchone()
            return dict(row)

        return await self.db.run(_op)

    async def list_topics_by_subject(
        self,
        subject_id: int,
        user_id: int | None = None,
    ) -> list[dict[str, Any]]:
        """List topics in a subject with aggregated vote counts and optional user vote."""
        uid = user_id if user_id is not None else -1
        return await self.db.fetch_all(
            """
            SELECT
                t.*,
                COALESCE(SUM(CASE WHEN v.status = 'hard' THEN 1 ELSE 0 END), 0) AS hard_count,
                COALESCE(SUM(CASE WHEN v.status = 'medium' THEN 1 ELSE 0 END), 0) AS medium_count,
                COALESCE(SUM(CASE WHEN v.status = 'easy' THEN 1 ELSE 0 END), 0) AS easy_count,
                COALESCE(SUM(CASE WHEN v.status = 'learned' THEN 1 ELSE 0 END), 0) AS learned_count,
                COUNT(DISTINCT v.id) AS total_votes,
                (SELECT COUNT(*) FROM materials m WHERE m.topic_id = t.id) AS material_count,
                (SELECT uv.status FROM votes uv WHERE uv.topic_id = t.id AND uv.user_id = ?) AS user_status
            FROM topics t
            LEFT JOIN votes v ON v.topic_id = t.id
            WHERE t.subject_id = ?
            GROUP BY t.id
            ORDER BY t.sort_order ASC, t.id ASC
            """,
            (uid, subject_id),
        )

    async def get_topic_detail(self, topic_id: int, user_id: int | None = None) -> dict[str, Any] | None:
        """Fetch topic with subject metadata, aggregated vote stats, and user's current status."""
        uid = user_id if user_id is not None else -1
        return await self.db.fetch_one(
            """
            SELECT
                t.*,
                s.name AS subject_name,
                s.emoji AS subject_emoji,
                COALESCE(SUM(CASE WHEN v.status = 'hard' THEN 1 ELSE 0 END), 0) AS hard_count,
                COALESCE(SUM(CASE WHEN v.status = 'medium' THEN 1 ELSE 0 END), 0) AS medium_count,
                COALESCE(SUM(CASE WHEN v.status = 'easy' THEN 1 ELSE 0 END), 0) AS easy_count,
                COALESCE(SUM(CASE WHEN v.status = 'learned' THEN 1 ELSE 0 END), 0) AS learned_count,
                COUNT(DISTINCT v.id) AS total_votes,
                (SELECT uv.status FROM votes uv WHERE uv.topic_id = t.id AND uv.user_id = ?) AS user_status,
                (SELECT sp.is_done FROM study_plans sp WHERE sp.topic_id = t.id AND sp.user_id = ?) AS in_plan_done
            FROM topics t
            JOIN subjects s ON s.id = t.subject_id
            LEFT JOIN votes v ON v.topic_id = t.id
            WHERE t.id = ?
            GROUP BY t.id
            """,
            (uid, uid, topic_id),
        )

    async def create_topic(
        self,
        subject_id: int,
        title: str,
        description: str = "",
        difficulty_level: str = "O'rta",
    ) -> dict[str, Any]:
        """Add a new topic under a subject."""
        clean_title = title.strip()

        def _op(conn: sqlite3.Connection) -> dict[str, Any]:
            max_order = conn.execute(
                "SELECT COALESCE(MAX(sort_order), 0) FROM topics WHERE subject_id = ?",
                (subject_id,),
            ).fetchone()[0]
            cur = conn.execute(
                """
                INSERT INTO topics (subject_id, title, description, difficulty_level, sort_order)
                VALUES (?, ?, ?, ?, ?)
                """,
                (subject_id, clean_title, description.strip(), difficulty_level.strip(), int(max_order) + 1),
            )
            row = conn.execute("SELECT * FROM topics WHERE id = ?", (cur.lastrowid,)).fetchone()
            return dict(row)

        return await self.db.run(_op)

    # ------------------------------------------------------------------
    # Votes
    # ------------------------------------------------------------------

    async def cast_vote(
        self,
        user_id: int,
        topic_id: int,
        status: str,
        *,
        created_at: str | None = None,
    ) -> dict[str, Any] | None:
        """Save/update user's vote for a topic and append an event for weekly/monthly stats."""
        if status not in VALID_VOTE_STATUSES:
            raise ValueError(f"Noto'g'ri ovoz holati: {status}")

        def _op(conn: sqlite3.Connection) -> dict[str, Any] | None:
            params_vote: tuple[Any, ...] = (
                (user_id, topic_id, status, created_at, created_at)
                if created_at
                else (user_id, topic_id, status)
            )
            if created_at:
                conn.execute(
                    """
                    INSERT INTO votes (user_id, topic_id, status, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(user_id, topic_id) DO UPDATE SET
                        status = excluded.status,
                        updated_at = excluded.updated_at
                    """,
                    params_vote,
                )
                conn.execute(
                    """
                    INSERT INTO vote_events (user_id, topic_id, status, created_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (user_id, topic_id, status, created_at),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO votes (user_id, topic_id, status)
                    VALUES (?, ?, ?)
                    ON CONFLICT(user_id, topic_id) DO UPDATE SET
                        status = excluded.status,
                        updated_at = datetime('now')
                    """,
                    params_vote,
                )
                conn.execute(
                    "INSERT INTO vote_events (user_id, topic_id, status) VALUES (?, ?, ?)",
                    (user_id, topic_id, status),
                )

            # If a user marks a topic as hard, add it to their personal study plan automatically.
            if status == "hard":
                conn.execute(
                    """
                    INSERT INTO study_plans (user_id, topic_id, is_done, note)
                    VALUES (?, ?, 0, 'Qiyin deb belgilangan')
                    ON CONFLICT(user_id, topic_id) DO UPDATE SET
                        is_done = 0,
                        note = 'Qiyin deb belgilangan'
                    """,
                    (user_id, topic_id),
                )
            elif status == "learned":
                conn.execute(
                    "UPDATE study_plans SET is_done = 1 WHERE user_id = ? AND topic_id = ?",
                    (user_id, topic_id),
                )

            row = conn.execute(
                """
                SELECT t.*, s.name AS subject_name, s.emoji AS subject_emoji,
                    COALESCE(SUM(CASE WHEN v.status = 'hard' THEN 1 ELSE 0 END), 0) AS hard_count,
                    COALESCE(SUM(CASE WHEN v.status = 'medium' THEN 1 ELSE 0 END), 0) AS medium_count,
                    COALESCE(SUM(CASE WHEN v.status = 'easy' THEN 1 ELSE 0 END), 0) AS easy_count,
                    COALESCE(SUM(CASE WHEN v.status = 'learned' THEN 1 ELSE 0 END), 0) AS learned_count,
                    COUNT(DISTINCT v.id) AS total_votes
                FROM topics t
                JOIN subjects s ON s.id = t.subject_id
                LEFT JOIN votes v ON v.topic_id = t.id
                WHERE t.id = ?
                GROUP BY t.id
                """,
                (topic_id,),
            ).fetchone()
            return dict(row) if row is not None else None

        return await self.db.run(_op)

    # ------------------------------------------------------------------
    # Materials
    # ------------------------------------------------------------------

    async def list_materials_for_topic(self, topic_id: int) -> list[dict[str, Any]]:
        """Return all materials linked to a topic."""
        return await self.db.fetch_all(
            "SELECT * FROM materials WHERE topic_id = ? ORDER BY id ASC",
            (topic_id,),
        )

    async def get_material(self, material_id: int) -> dict[str, Any] | None:
        """Fetch a single material row with topic/subject info."""
        return await self.db.fetch_one(
            """
            SELECT m.*, t.title AS topic_title, s.name AS subject_name, s.emoji AS subject_emoji
            FROM materials m
            JOIN topics t ON t.id = m.topic_id
            JOIN subjects s ON s.id = t.subject_id
            WHERE m.id = ?
            """,
            (material_id,),
        )

    async def add_material(
        self,
        topic_id: int,
        title: str,
        material_type: str = "textbook",
        url: str = "",
        telegram_file_id: str = "",
        pages_hint: str = "",
        description: str = "",
        added_by: int | None = None,
    ) -> dict[str, Any]:
        """Attach a textbook page, PDF, link, video or plan to a topic."""
        if material_type not in VALID_MATERIAL_TYPES:
            raise ValueError(f"Noto'g'ri material turi: {material_type}")

        def _op(conn: sqlite3.Connection) -> dict[str, Any]:
            cur = conn.execute(
                """
                INSERT INTO materials (
                    topic_id, title, material_type, url, telegram_file_id,
                    pages_hint, description, added_by
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    topic_id,
                    title.strip(),
                    material_type,
                    url.strip(),
                    telegram_file_id.strip(),
                    pages_hint.strip(),
                    description.strip(),
                    added_by,
                ),
            )
            row = conn.execute("SELECT * FROM materials WHERE id = ?", (cur.lastrowid,)).fetchone()
            return dict(row)

        return await self.db.run(_op)

    async def list_materials_by_subject(self, subject_id: int) -> list[dict[str, Any]]:
        """List all materials under a subject grouped cleanly by topic order."""
        return await self.db.fetch_all(
            """
            SELECT m.*, t.title AS topic_title
            FROM materials m
            JOIN topics t ON t.id = m.topic_id
            WHERE t.subject_id = ?
            ORDER BY t.sort_order ASC, m.id ASC
            """,
            (subject_id,),
        )

    # ------------------------------------------------------------------
    # Personal Study Plan
    # ------------------------------------------------------------------

    async def toggle_study_plan_item(self, user_id: int, topic_id: int) -> bool:
        """Add topic to study plan if absent, or toggle done/undone if present. Returns True if in plan & active."""
        def _op(conn: sqlite3.Connection) -> bool:
            row = conn.execute(
                "SELECT id, is_done FROM study_plans WHERE user_id = ? AND topic_id = ?",
                (user_id, topic_id),
            ).fetchone()
            if row is None:
                conn.execute(
                    "INSERT INTO study_plans (user_id, topic_id, is_done, note) VALUES (?, ?, 0, 'Qo''lda qo''shilgan')",
                    (user_id, topic_id),
                )
                return True
            new_done = 0 if row["is_done"] else 1
            conn.execute("UPDATE study_plans SET is_done = ? WHERE id = ?", (new_done, row["id"]))
            return not bool(new_done)

        return await self.db.run(_op)

    async def list_user_study_plan(self, user_id: int) -> list[dict[str, Any]]:
        """Return user's study plan topics prioritized by unfinished & community difficulty."""
        return await self.db.fetch_all(
            """
            SELECT
                sp.*,
                t.title AS topic_title,
                t.subject_id,
                s.name AS subject_name,
                s.emoji AS subject_emoji,
                (SELECT COUNT(*) FROM votes v WHERE v.topic_id = t.id AND v.status = 'hard') AS hard_count,
                (SELECT COUNT(*) FROM materials m WHERE m.topic_id = t.id) AS material_count
            FROM study_plans sp
            JOIN topics t ON t.id = sp.topic_id
            JOIN subjects s ON s.id = t.subject_id
            WHERE sp.user_id = ?
            ORDER BY sp.is_done ASC, hard_count DESC, sp.created_at ASC
            """,
            (user_id,),
        )
