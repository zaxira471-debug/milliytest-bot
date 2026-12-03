"""Background daily reminder and exam countdown timer service."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from typing import Any

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError

from bot.config import Settings
from bot.db.models import Repository
from bot.services.analytics import AnalyticsService, days_until_exam

logger = logging.getLogger(__name__)


def format_daily_reminder_text(
    *,
    full_name: str,
    days_left: int | None,
    hard_topics: list[dict[str, Any]],
) -> str:
    """Build a friendly Uzbek reminder message with exam countdown and weak topics."""
    lines = [f"⏰ <b>Kunlik eslatma, {full_name}!</b>", ""]
    if days_left is not None:
        if days_left > 0:
            lines.append(f"📅 Milliy sertifikat imtihonigacha <b>{days_left} kun</b> qoldi.")
        elif days_left == 0:
            lines.append("🎯 <b>Bugun imtihon kuni!</b> O'zingizga ishoning, omad!")
        else:
            lines.append("📅 Belgilangan imtihon sanasi o'tib ketgan — yangi sana kiritishingiz mumkin.")
    else:
        lines.append("📅 Imtihon sanasi hali kiritilmagan (Taymer bo'limidan belgilashingiz mumkin).")

    if hard_topics:
        lines.append("")
        lines.append("🔥 <b>Bugun takrorlash tavsiya etiladigan qiyin mavzular:</b>")
        for idx, item in enumerate(hard_topics[:3], start=1):
            lines.append(
                f"{idx}. {item['subject_emoji']} <b>{item['subject_name']}</b> — {item['topic_title']}"
            )
    else:
        lines.append("")
        lines.append("📘 Bugun kamida 1 ta yangi mavzuni ko'rib chiqing va qiyinlik darajasini belgilang!")

    lines.append("")
    lines.append("💡 <i>Materiallar va shaxsiy rejangizni ko'rish uchun /start ni bosing.</i>")
    return "\n".join(lines)


async def send_due_reminders(
    bot: Bot,
    repo: Repository,
    analytics: AnalyticsService,
    settings: Settings,
    *,
    now: datetime | None = None,
) -> int:
    """Send daily reminders to all eligible users for the current minute. Returns sent count."""
    current = now or datetime.now(settings.tz)
    hhmm = current.strftime("%H:%M")
    today_iso = current.date().isoformat()
    due_users = await repo.get_due_reminder_users(hhmm, today_iso)
    sent = 0

    for user in due_users:
        uid = int(user["user_id"])
        stats = await analytics.get_personal_stats(uid, settings.tz)
        days_left = days_until_exam(user.get("exam_date"), settings.tz, today=current.date())
        text = format_daily_reminder_text(
            full_name=user.get("full_name") or "Do'stim",
            days_left=days_left,
            hard_topics=stats.get("hard_topics", []),
        )
        try:
            await bot.send_message(chat_id=uid, text=text, parse_mode="HTML")
            await repo.mark_reminded(uid, today_iso)
            sent += 1
        except TelegramForbiddenError:
            # User blocked the bot; disable reminder cleanly so we stop retrying.
            logger.info("User %s blocked the bot; disabling daily reminder.", uid)
            await repo.set_reminder(uid, enabled=False)
        except TelegramBadRequest as exc:
            logger.warning("Failed to send reminder to %s: %s", uid, exc)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Unexpected error sending reminder to %s: %s", uid, exc)

    return sent


class ReminderScheduler:
    """Simple asyncio background loop for checking due reminders."""

    def __init__(
        self,
        bot: Bot,
        repo: Repository,
        analytics: AnalyticsService,
        settings: Settings,
    ) -> None:
        self.bot = bot
        self.repo = repo
        self.analytics = analytics
        self.settings = settings
        self._task: asyncio.Task[None] | None = None
        self._stop = asyncio.Event()

    def start(self) -> None:
        """Start the background loop task if not already running."""
        if self._task is None or self._task.done():
            self._stop.clear()
            self._task = asyncio.create_task(self._run(), name="milliytest-reminder-scheduler")

    async def stop(self) -> None:
        """Signal loop to stop and wait cleanly."""
        self._stop.set()
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    async def _run(self) -> None:
        while not self._stop.is_set():
            try:
                await send_due_reminders(self.bot, self.repo, self.analytics, self.settings)
            except Exception as exc:  # noqa: BLE001
                logger.exception("Reminder tick error: %s", exc)
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=self.settings.reminder_poll_seconds)
            except TimeoutError:
                continue
            except asyncio.CancelledError:
                break
