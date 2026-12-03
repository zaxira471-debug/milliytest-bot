"""Entrypoint for running MilliyTest Bot."""

from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand

from bot.config import Settings, load_settings
from bot.db.database import Database
from bot.db.models import Repository
from bot.db.seed import seed_initial_data
from bot.handlers import build_root_router
from bot.services.analytics import AnalyticsService
from bot.services.scheduler import ReminderScheduler


async def build_dispatcher(
    db: Database,
    settings: Settings,
) -> tuple[Dispatcher, Repository, AnalyticsService]:
    """Initialize DB, seed initial data, and construct wired Dispatcher."""
    await db.init()
    await seed_initial_data(db)

    repo = Repository(db)
    analytics = AnalyticsService(db)

    dp = Dispatcher(storage=MemoryStorage())
    dp["db"] = db
    dp["repo"] = repo
    dp["analytics"] = analytics
    dp["settings"] = settings
    dp.include_router(build_root_router())
    return dp, repo, analytics


async def set_bot_commands(bot: Bot) -> None:
    """Register clean Uzbek slash commands in Telegram menu."""
    await bot.set_my_commands(
        [
            BotCommand(command="start", description="🏠 Bosh menyu"),
            BotCommand(command="subjects", description="📚 Fan va mavzular"),
            BotCommand(command="top", description="🔥 TOP-10 eng qiyin mavzular"),
            BotCommand(command="stats", description="📊 Shaxsiy va davriy statistika"),
            BotCommand(command="materials", description="📖 Darslik materiallari"),
            BotCommand(command="plan", description="🗓 Shaxsiy tayyorlik rejasi"),
            BotCommand(command="timer", description="⏰ Eslatma va imtihon taymeri"),
            BotCommand(command="teacher", description="👨‍🏫 O'qituvchi / Analitika paneli"),
            BotCommand(command="help", description="ℹ️ Loyiha haqida"),
        ]
    )


async def run_bot() -> None:
    """Start polling and background reminder scheduler."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    settings = load_settings(require_token=True)
    db = Database(settings.db_path)
    dp, repo, analytics = await build_dispatcher(db, settings)

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    scheduler = ReminderScheduler(bot, repo, analytics, settings)

    try:
        await set_bot_commands(bot)
        scheduler.start()
        logging.info("MilliyTest Bot ishga tushdi (DB: %s)", settings.db_path)
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await scheduler.stop()
        await bot.session.close()
        await db.close()


def main() -> None:
    """CLI entrypoint."""
    try:
        asyncio.run(run_bot())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
