"""Analytics, TOP-10 rankings, personal progress, study plans, and teacher insights."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from bot.db.database import Database


def make_bar(percent: float, width: int = 10) -> str:
    """Render an ASCII/Unicode progress bar for Telegram messages."""
    clamped = max(0.0, min(100.0, percent))
    filled = round((clamped / 100.0) * width)
    return "🟩" * filled + "⬜" * (width - filled)


def days_until_exam(exam_date_str: str | None, tz: ZoneInfo, *, today: date | None = None) -> int | None:
    """Return number of calendar days remaining until exam_date (YYYY-MM-DD), or None."""
    if not exam_date_str:
        return None
    try:
        target = date.fromisoformat(exam_date_str)
    except ValueError:
        return None
    current = today or datetime.now(tz).date()
    return (target - current).days


class AnalyticsService:
    """Aggregation queries for MilliyTest Bot."""

    def __init__(self, db: Database) -> None:
        self.db = db

    async def get_top_hard_topics(
        self,
        *,
        subject_id: int | None = None,
        days: int | None = None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """Return TOP-N hardest topics overall or for a subject/window."""
        params: list[Any] = []
        subject_filter = ""
        if subject_id is not None:
            subject_filter = "AND t.subject_id = ?"
            params.append(subject_id)

        if days is not None:
            # Weekly/monthly stats read from timestamped vote_events.
            query = f"""
                SELECT
                    t.id AS topic_id,
                    t.title AS topic_title,
                    s.id AS subject_id,
                    s.name AS subject_name,
                    s.emoji AS subject_emoji,
                    SUM(CASE WHEN ve.status = 'hard' THEN 1 ELSE 0 END) AS hard_count,
                    COUNT(ve.id) AS total_votes,
                    (SELECT COUNT(*) FROM materials m WHERE m.topic_id = t.id) AS material_count
                FROM vote_events ve
                JOIN topics t ON t.id = ve.topic_id
                JOIN subjects s ON s.id = t.subject_id
                WHERE datetime(ve.created_at) >= datetime('now', ?)
                {subject_filter}
                GROUP BY t.id
                HAVING hard_count > 0
                ORDER BY hard_count DESC, total_votes DESC, t.id ASC
                LIMIT ?
            """
            rows = await self.db.fetch_all(query, (f"-{days} days", *params, limit))
        else:
            query = f"""
                SELECT
                    t.id AS topic_id,
                    t.title AS topic_title,
                    s.id AS subject_id,
                    s.name AS subject_name,
                    s.emoji AS subject_emoji,
                    SUM(CASE WHEN v.status = 'hard' THEN 1 ELSE 0 END) AS hard_count,
                    COUNT(v.id) AS total_votes,
                    (SELECT COUNT(*) FROM materials m WHERE m.topic_id = t.id) AS material_count
                FROM votes v
                JOIN topics t ON t.id = v.topic_id
                JOIN subjects s ON s.id = t.subject_id
                WHERE 1 = 1
                {subject_filter}
                GROUP BY t.id
                HAVING hard_count > 0
                ORDER BY hard_count DESC, total_votes DESC, t.id ASC
                LIMIT ?
            """
            rows = await self.db.fetch_all(query, (*params, limit))

        for row in rows:
            total = row["total_votes"] or 1
            row["hard_percent"] = round((row["hard_count"] / total) * 100)
        return rows

    async def get_period_activity(self, *, days: int = 7, tz: ZoneInfo | None = None) -> dict[str, Any]:
        """Return day-by-day vote activity and summary totals for the past N days."""
        raw_days = await self.db.fetch_all(
            """
            SELECT
                date(created_at) AS day,
                SUM(CASE WHEN status = 'hard' THEN 1 ELSE 0 END) AS hard_votes,
                SUM(CASE WHEN status != 'hard' THEN 1 ELSE 0 END) AS other_votes,
                COUNT(*) AS total_votes
            FROM vote_events
            WHERE datetime(created_at) >= datetime('now', ?)
            GROUP BY date(created_at)
            ORDER BY day ASC
            """,
            (f"-{days} days",),
        )
        by_day = {r["day"]: r for r in raw_days}
        now_date = datetime.now(tz).date() if tz else datetime.utcnow().date()
        series: list[dict[str, Any]] = []
        for offset in range(days - 1, -1, -1):
            d = (now_date - timedelta(days=offset)).isoformat()
            item = by_day.get(d, {"day": d, "hard_votes": 0, "other_votes": 0, "total_votes": 0})
            series.append(item)

        top_topics = await self.get_top_hard_topics(days=days, limit=5)
        totals = {
            "total_votes": sum(int(x["total_votes"]) for x in series),
            "hard_votes": sum(int(x["hard_votes"]) for x in series),
            "other_votes": sum(int(x["other_votes"]) for x in series),
        }
        return {"days": days, "series": series, "top_topics": top_topics, "totals": totals}

    async def get_personal_stats(self, user_id: int, tz: ZoneInfo) -> dict[str, Any]:
        """Return user's personal analytics, completion %, per-subject breakdown, and exam countdown."""
        user = await self.db.fetch_one("SELECT * FROM users WHERE user_id = ?", (user_id,))
        totals_row = await self.db.fetch_one("SELECT COUNT(*) AS total_topics FROM topics")
        total_topics = int((totals_row or {}).get("total_topics", 0))

        vote_rows = await self.db.fetch_all(
            """
            SELECT v.status, COUNT(*) AS cnt
            FROM votes v
            WHERE v.user_id = ?
            GROUP BY v.status
            """,
            (user_id,),
        )
        counts = {"hard": 0, "medium": 0, "easy": 0, "learned": 0}
        for r in vote_rows:
            counts[r["status"]] = int(r["cnt"])

        voted_total = sum(counts.values())
        # Completion reflects mastered topics + assessed easy/medium confidence.
        completed_units = counts["learned"] + counts["easy"] + 0.5 * counts["medium"]
        completion_pct = round((completed_units / total_topics) * 100) if total_topics else 0

        subject_breakdown = await self.db.fetch_all(
            """
            SELECT
                s.id,
                s.name,
                s.emoji,
                COUNT(DISTINCT t.id) AS topic_count,
                SUM(CASE WHEN v.status = 'hard' THEN 1 ELSE 0 END) AS hard_count,
                SUM(CASE WHEN v.status IN ('learned', 'easy') THEN 1 ELSE 0 END) AS done_count,
                COUNT(v.id) AS assessed_count
            FROM subjects s
            LEFT JOIN topics t ON t.subject_id = s.id
            LEFT JOIN votes v ON v.topic_id = t.id AND v.user_id = ?
            WHERE s.is_active = 1
            GROUP BY s.id
            ORDER BY s.sort_order ASC, s.id ASC
            """,
            (user_id,),
        )
        for row in subject_breakdown:
            tc = int(row["topic_count"] or 0)
            dc = int(row["done_count"] or 0)
            row["percent"] = round((dc / tc) * 100) if tc else 0

        hard_topics = await self.db.fetch_all(
            """
            SELECT t.id AS topic_id, t.title AS topic_title, s.name AS subject_name, s.emoji AS subject_emoji
            FROM votes v
            JOIN topics t ON t.id = v.topic_id
            JOIN subjects s ON s.id = t.subject_id
            WHERE v.user_id = ? AND v.status = 'hard'
            ORDER BY v.updated_at DESC
            """,
            (user_id,),
        )

        exam_date = (user or {}).get("exam_date")
        days_left = days_until_exam(exam_date, tz)

        return {
            "user": user,
            "total_topics": total_topics,
            "voted_total": voted_total,
            "counts": counts,
            "completion_pct": min(100, completion_pct),
            "subject_breakdown": subject_breakdown,
            "hard_topics": hard_topics,
            "exam_date": exam_date,
            "days_left": days_left,
        }

    async def build_personal_study_plan(self, user_id: int, tz: ZoneInfo) -> dict[str, Any]:
        """Generate a day-by-day preparation schedule from user's hard/planned topics."""
        user = await self.db.fetch_one("SELECT * FROM users WHERE user_id = ?", (user_id,))
        days_left = days_until_exam((user or {}).get("exam_date"), tz)
        horizon_days = max(3, min(14, days_left)) if days_left is not None and days_left > 0 else 7

        planned = await self.db.fetch_all(
            """
            SELECT
                sp.topic_id,
                sp.is_done,
                t.title AS topic_title,
                s.name AS subject_name,
                s.emoji AS subject_emoji,
                (SELECT COUNT(*) FROM materials m WHERE m.topic_id = t.id) AS material_count,
                (SELECT m.title FROM materials m WHERE m.topic_id = t.id ORDER BY m.id ASC LIMIT 1) AS first_material
            FROM study_plans sp
            JOIN topics t ON t.id = sp.topic_id
            JOIN subjects s ON s.id = t.subject_id
            WHERE sp.user_id = ? AND sp.is_done = 0
            ORDER BY sp.created_at ASC
            """,
            (user_id,),
        )

        source = "personal"
        if not planned:
            # If student hasn't marked topics yet, recommend top community weak topics.
            planned = await self.db.fetch_all(
                """
                SELECT
                    t.id AS topic_id,
                    0 AS is_done,
                    t.title AS topic_title,
                    s.name AS subject_name,
                    s.emoji AS subject_emoji,
                    (SELECT COUNT(*) FROM materials m WHERE m.topic_id = t.id) AS material_count,
                    (SELECT m.title FROM materials m WHERE m.topic_id = t.id ORDER BY m.id ASC LIMIT 1) AS first_material,
                    COUNT(v.id) AS votes_cnt
                FROM topics t
                JOIN subjects s ON s.id = t.subject_id
                LEFT JOIN votes v ON v.topic_id = t.id AND v.status = 'hard'
                GROUP BY t.id
                ORDER BY votes_cnt DESC, t.sort_order ASC
                LIMIT 6
                """
            )
            source = "recommended"

        start_date = datetime.now(tz).date()
        schedule: list[dict[str, Any]] = []
        for idx, item in enumerate(planned[:10]):
            day_offset = idx if horizon_days >= len(planned[:10]) else (idx * horizon_days) // len(planned[:10])
            target_day = start_date + timedelta(days=day_offset)
            schedule.append(
                {
                    "day_index": idx + 1,
                    "date": target_day.isoformat(),
                    **item,
                }
            )

        return {
            "source": source,
            "days_left": days_left,
            "items": schedule,
        }

    async def get_teacher_insights(self) -> dict[str, Any]:
        """Classroom/Teacher analytics: weak subjects, weak topics, recent 7d spikes, and topics missing materials."""
        overview = await self.db.fetch_one(
            """
            SELECT
                (SELECT COUNT(*) FROM users) AS total_users,
                (SELECT COUNT(DISTINCT user_id) FROM votes) AS active_voters,
                (SELECT COUNT(*) FROM votes) AS total_votes,
                (SELECT COUNT(*) FROM votes WHERE status = 'hard') AS total_hard_votes,
                (SELECT COUNT(*) FROM votes WHERE status = 'learned') AS total_learned_votes
            """
        )
        weak_subjects = await self.db.fetch_all(
            """
            SELECT
                s.id,
                s.name,
                s.emoji,
                COUNT(v.id) AS total_votes,
                SUM(CASE WHEN v.status = 'hard' THEN 1 ELSE 0 END) AS hard_votes
            FROM subjects s
            LEFT JOIN topics t ON t.subject_id = s.id
            LEFT JOIN votes v ON v.topic_id = t.id
            WHERE s.is_active = 1
            GROUP BY s.id
            ORDER BY hard_votes DESC, total_votes DESC
            """
        )
        weak_topics = await self.get_top_hard_topics(limit=10)
        weekly_spikes = await self.get_top_hard_topics(days=7, limit=5)
        topics_without_materials = await self.db.fetch_all(
            """
            SELECT
                t.id AS topic_id,
                t.title AS topic_title,
                s.name AS subject_name,
                SUM(CASE WHEN v.status = 'hard' THEN 1 ELSE 0 END) AS hard_count
            FROM topics t
            JOIN subjects s ON s.id = t.subject_id
            LEFT JOIN votes v ON v.topic_id = t.id
            LEFT JOIN materials m ON m.topic_id = t.id
            GROUP BY t.id
            HAVING COUNT(m.id) = 0
            ORDER BY hard_count DESC, t.id ASC
            LIMIT 8
            """
        )
        return {
            "overview": overview or {},
            "weak_subjects": weak_subjects,
            "weak_topics": weak_topics,
            "weekly_spikes": weekly_spikes,
            "topics_without_materials": topics_without_materials,
        }
