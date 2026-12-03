"""Tests for daily reminder scheduler and forbidden-error cleanup."""

from __future__ import annotations

from datetime import datetime, timedelta

from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError
from aiogram.methods import SendMessage

from bot.config import Settings
from bot.db.models import Repository
from bot.services.analytics import AnalyticsService
from bot.services.scheduler import send_due_reminders
from tests.conftest import DummyBotSession


async def test_due_reminders_send_once_per_day(
    repo: Repository,
    analytics: AnalyticsService,
    settings: Settings,
) -> None:
    await repo.upsert_user(701, "student701", "Sardor")
    exam_day = (datetime.now(settings.tz).date() + timedelta(days=5)).isoformat()
    await repo.set_exam_date(701, exam_day)
    await repo.set_reminder(701, enabled=True, reminder_time="20:00")

    session = DummyBotSession()
    bot = Bot(token=settings.bot_token, session=session)
    try:
        now = datetime.now(settings.tz).replace(hour=20, minute=0, second=0, microsecond=0)
        sent_first = await send_due_reminders(bot, repo, analytics, settings, now=now)
        assert sent_first == 1
        assert "5 kun" in session.calls[0].payload["text"]

        # Same minute again on the same day must not send a duplicate reminder
        sent_second = await send_due_reminders(bot, repo, analytics, settings, now=now)
        assert sent_second == 0
    finally:
        await bot.session.close()


async def test_forbidden_error_disables_reminder(
    repo: Repository,
    analytics: AnalyticsService,
    settings: Settings,
) -> None:
    class BlockingSession(DummyBotSession):
        async def make_request(self, bot: Bot, method, timeout=None):
            raise TelegramForbiddenError(method=SendMessage(chat_id=702, text="x"), message="Forbidden")

    await repo.upsert_user(702, "blocked", "Blocked User")
    await repo.set_reminder(702, enabled=True, reminder_time="09:00")

    bot = Bot(token=settings.bot_token, session=BlockingSession())
    try:
        now = datetime.now(settings.tz).replace(hour=9, minute=0, second=0, microsecond=0)
        sent = await send_due_reminders(bot, repo, analytics, settings, now=now)
        assert sent == 0
        user = await repo.get_user(702)
        assert user is not None
        assert user["reminder_enabled"] == 0
    finally:
        await bot.session.close()
