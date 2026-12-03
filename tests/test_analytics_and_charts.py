"""Tests for TOP-10 rankings, weekly/monthly stats, personal progress, teacher insights, and PNG charts."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from bot.config import Settings
from bot.db.models import Repository
from bot.services.analytics import AnalyticsService
from bot.services.charts import (
    render_activity_chart,
    render_personal_progress_chart,
    render_top_topics_chart,
)

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


async def test_top_hard_topics_and_period_filters(
    repo: Repository,
    analytics: AnalyticsService,
    settings: Settings,
) -> None:
    await repo.upsert_user(1, "u1", "User 1")
    await repo.upsert_user(2, "u2", "User 2")
    subjects = await repo.list_subjects()
    math_topics = await repo.list_topics_by_subject(subjects[0]["id"])
    eng_topics = await repo.list_topics_by_subject(subjects[1]["id"])

    recent_ts = (datetime.now(timezone.utc) - timedelta(days=2)).strftime("%Y-%m-%d %H:%M:%S")
    old_ts = (datetime.now(timezone.utc) - timedelta(days=20)).strftime("%Y-%m-%d %H:%M:%S")

    await repo.cast_vote(1, math_topics[0]["id"], "hard", created_at=recent_ts)
    await repo.cast_vote(2, math_topics[0]["id"], "hard", created_at=recent_ts)
    await repo.cast_vote(1, eng_topics[0]["id"], "hard", created_at=old_ts)
    await repo.cast_vote(2, eng_topics[0]["id"], "easy", created_at=old_ts)

    top_all = await analytics.get_top_hard_topics(limit=10)
    assert top_all[0]["topic_id"] == math_topics[0]["id"]
    assert top_all[0]["hard_count"] == 2
    assert top_all[0]["hard_percent"] == 100

    top_7d = await analytics.get_top_hard_topics(days=7, limit=10)
    assert len(top_7d) == 1
    assert top_7d[0]["topic_id"] == math_topics[0]["id"]

    top_30d = await analytics.get_top_hard_topics(days=30, limit=10)
    assert len(top_30d) == 2

    act_7 = await analytics.get_period_activity(days=7, tz=settings.tz)
    assert len(act_7["series"]) == 7
    assert act_7["totals"]["hard_votes"] == 2

    act_30 = await analytics.get_period_activity(days=30, tz=settings.tz)
    assert len(act_30["series"]) == 30
    assert act_30["totals"]["total_votes"] == 4


async def test_personal_stats_study_plan_and_teacher_insights(
    repo: Repository,
    analytics: AnalyticsService,
    settings: Settings,
) -> None:
    await repo.upsert_user(55, "s55", "Madina")
    target_date = (datetime.now(settings.tz).date() + timedelta(days=10)).isoformat()
    await repo.set_exam_date(55, target_date)

    subjects = await repo.list_subjects()
    topics = await repo.list_topics_by_subject(subjects[0]["id"])
    await repo.cast_vote(55, topics[0]["id"], "hard")
    await repo.cast_vote(55, topics[1]["id"], "learned")

    stats = await analytics.get_personal_stats(55, settings.tz)
    assert stats["days_left"] == 10
    assert stats["counts"]["hard"] == 1
    assert stats["counts"]["learned"] == 1
    assert stats["completion_pct"] > 0

    plan = await analytics.build_personal_study_plan(55, settings.tz)
    assert plan["source"] == "personal"
    assert len(plan["items"]) == 1
    assert plan["items"][0]["topic_id"] == topics[0]["id"]

    insights = await analytics.get_teacher_insights()
    assert insights["overview"]["total_users"] == 1
    assert insights["weak_topics"][0]["topic_id"] == topics[0]["id"]

    # Charts generate valid non-empty PNGs
    png_top = render_top_topics_chart(insights["weak_topics"])
    png_act = render_activity_chart(await analytics.get_period_activity(days=7, tz=settings.tz))
    png_personal = render_personal_progress_chart(stats, full_name="Madina")
    for payload in (png_top, png_act, png_personal):
        assert payload.startswith(PNG_MAGIC)
        assert len(payload) > 3000
