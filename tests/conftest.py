"""Shared test fixtures for MilliyTest Bot."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
from aiogram import Bot
from aiogram.client.session.base import BaseSession
from aiogram.methods import TelegramMethod
from aiogram.types import Chat, User

from bot.config import Settings
from bot.db.database import Database
from bot.db.models import Repository
from bot.db.seed import seed_initial_data
from bot.main import build_dispatcher
from bot.services.analytics import AnalyticsService


@dataclass
class RecordedCall:
    method_name: str
    payload: dict[str, Any]


class DummyBotSession(BaseSession):
    """In-memory aiogram session that records Telegram API calls without network access."""

    def __init__(self) -> None:
        super().__init__()
        self.calls: list[RecordedCall] = []
        self._msg_seq = 100

    async def make_request(self, bot: Bot, method: TelegramMethod[Any], timeout: int | None = None) -> Any:
        name = method.__api_method__
        payload = method.model_dump(exclude_none=True)
        self.calls.append(RecordedCall(method_name=name, payload=payload))
        self._msg_seq += 1
        if name in {"sendMessage", "sendPhoto", "sendDocument", "editMessageText"}:
            return {
                "message_id": self._msg_seq,
                "date": 1700000000,
                "chat": {"id": payload.get("chat_id", 1), "type": "private"},
                "text": payload.get("text", payload.get("caption", "")),
            }
        return True

    async def stream_content(self, url: str, headers: dict[str, Any] | None = None, timeout: int = 30, chunk_size: int = 65536, raise_for_status: bool = True):
        if False:  # pragma: no cover
            yield b""

    async def close(self) -> None:
        return None


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        bot_token="123456:TESTTOKENVALUE",
        admin_ids=(999001,),
        db_path=tmp_path / "test_milliytest.db",
        timezone_name="Asia/Tashkent",
        default_reminder_time="20:00",
        reminder_poll_seconds=30,
    )


@pytest.fixture
async def db(settings: Settings) -> Database:
    database = Database(settings.db_path)
    await database.init()
    await seed_initial_data(database)
    yield database
    await database.close()


@pytest.fixture
def repo(db: Database) -> Repository:
    return Repository(db)


@pytest.fixture
def analytics(db: Database) -> AnalyticsService:
    return AnalyticsService(db)


@pytest.fixture
async def bot_harness(tmp_path: Path, settings: Settings):
    database = Database(tmp_path / "harness.db")
    dp, repo, analytics = await build_dispatcher(database, settings)
    session = DummyBotSession()
    bot = Bot(token=settings.bot_token, session=session)
    yield dp, bot, session, repo, analytics, settings
    await bot.session.close()
    await database.close()


def tg_user(user_id: int = 1001, full_name: str = "Ali Valiyev", username: str = "alivali") -> User:
    return User(id=user_id, is_bot=False, first_name=full_name, username=username)


def tg_chat(chat_id: int = 1001) -> Chat:
    return Chat(id=chat_id, type="private")
