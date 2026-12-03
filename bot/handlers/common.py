"""Shared handler utilities (safe HTML escaping, safe message editing, PNG sending)."""

from __future__ import annotations

import html
from typing import Any

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import BufferedInputFile, CallbackQuery, InlineKeyboardMarkup, Message, User

from bot.config import Settings
from bot.db.models import Repository


def esc(text: Any) -> str:
    """Escape dynamic text for Telegram HTML parse mode."""
    return html.escape(str(text or ""), quote=False)


async def ensure_user(repo: Repository, tg_user: User | None, settings: Settings) -> dict[str, Any]:
    """Ensure the Telegram user exists in SQLite and return their row."""
    if tg_user is None:
        return {"user_id": 0, "full_name": "Mehmon", "role": "student", "reminder_time": settings.default_reminder_time}
    return await repo.upsert_user(
        user_id=tg_user.id,
        username=tg_user.username,
        full_name=tg_user.full_name,
        default_reminder_time=settings.default_reminder_time,
    )


def can_manage_content(user_row: dict[str, Any], user_id: int, settings: Settings) -> bool:
    """Return True if user is in ADMIN_IDS or switched to teacher mode."""
    return user_id in settings.admin_ids or user_row.get("role") == "teacher"


async def safe_edit_text(
    target: CallbackQuery,
    text: str,
    *,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> None:
    """Edit callback message safely, falling back to sending a new message if needed."""
    msg = target.message
    if not isinstance(msg, Message):
        return
    try:
        await msg.edit_text(text, reply_markup=reply_markup, parse_mode="HTML")
    except TelegramBadRequest as exc:
        err = str(exc).lower()
        if "message is not modified" in err:
            return
        await msg.answer(text, reply_markup=reply_markup, parse_mode="HTML")


async def send_png_bytes(
    target_msg: Message,
    png_bytes: bytes,
    *,
    filename: str,
    caption: str,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> None:
    """Send in-memory PNG bytes as a Telegram photo."""
    photo = BufferedInputFile(png_bytes, filename=filename)
    await target_msg.answer_photo(
        photo=photo,
        caption=caption,
        reply_markup=reply_markup,
        parse_mode="HTML",
    )
