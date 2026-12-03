"""Daily reminder settings and exam calendar countdown FSM handlers."""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from bot.config import Settings
from bot.db.models import Repository
from bot.handlers.common import ensure_user, esc, safe_edit_text
from bot.keyboards.callbacks import NavCb, TimerCb
from bot.keyboards.menus import timer_keyboard
from bot.services.analytics import days_until_exam

router = Router(name="reminders")


class TimerStates(StatesGroup):
    waiting_time = State()
    waiting_exam_date = State()


def parse_user_time(raw: str) -> str | None:
    """Parse HH:MM or H:MM (24h) into canonical HH:MM, or return None if invalid."""
    match = re.fullmatch(r"\s*(\d{1,2})[:.\-\s](\d{2})\s*", raw or "")
    if not match:
        return None
    hour, minute = int(match.group(1)), int(match.group(2))
    if 0 <= hour <= 23 and 0 <= minute <= 59:
        return f"{hour:02d}:{minute:02d}"
    return None


def parse_exam_date(raw: str) -> date | None:
    """Parse DD.MM.YYYY or YYYY-MM-DD into a date object, or None."""
    cleaned = (raw or "").strip()
    for fmt in ("%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
    return None


def _cancel_kb() -> Any:
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="❌ Bekor qilish", callback_data=NavCb(action="timer").pack()))
    return kb.as_markup()


def _format_timer_text(user_row: dict[str, Any], tz: ZoneInfo, tz_name: str) -> str:
    enabled = bool(user_row.get("reminder_enabled"))
    rem_time = user_row.get("reminder_time") or "20:00"
    exam_date = user_row.get("exam_date")
    days_left = days_until_exam(exam_date, tz)

    status_str = "🔔 <b>YOQILGAN</b>" if enabled else "🔕 <b>O'CHIRILGAN</b>"
    if exam_date and days_left is not None:
        if days_left > 0:
            exam_str = f"📅 <b>{esc(exam_date)}</b> — imtihongacha <b>{days_left} kun</b> qoldi!"
        elif days_left == 0:
            exam_str = f"🎯 <b>{esc(exam_date)}</b> — Bugun imtihon kuni!"
        else:
            exam_str = f"📅 <b>{esc(exam_date)}</b> (sanasi o'tib ketgan)"
    else:
        exam_str = "📅 <i>Imtihon sanasi kiritilmagan</i>"

    return (
        "⏰ <b>Kunlik eslatma va imtihon taymeri</b>\n\n"
        f"Holat: {status_str}\n"
        f"🕒 Eslatma vaqti: <b>{esc(rem_time)}</b> (<code>{esc(tz_name)}</code>)\n"
        f"{exam_str}\n\n"
        "<i>Har kuni belgilangan vaqtda bot sizga qolgan kunlar soni va takrorlash "
        "kerak bo'lgan eng qiyin mavzularni eslatib turadi.</i>"
    )


@router.message(Command("timer"))
@router.message(F.text == "⏰ Eslatma va taymer")
async def msg_timer(message: Message, state: FSMContext, repo: Repository, settings: Settings) -> None:
    await state.clear()
    user_row = await ensure_user(repo, message.from_user, settings)
    await message.answer(
        _format_timer_text(user_row, settings.tz, settings.timezone_name),
        reply_markup=timer_keyboard(
            enabled=bool(user_row.get("reminder_enabled")),
            has_exam_date=bool(user_row.get("exam_date")),
        ),
        parse_mode="HTML",
    )


@router.callback_query(NavCb.filter(F.action == "timer"))
async def cb_timer_home(call: CallbackQuery, state: FSMContext, repo: Repository, settings: Settings) -> None:
    await state.clear()
    user_row = await ensure_user(repo, call.from_user, settings)
    await safe_edit_text(
        call,
        _format_timer_text(user_row, settings.tz, settings.timezone_name),
        reply_markup=timer_keyboard(
            enabled=bool(user_row.get("reminder_enabled")),
            has_exam_date=bool(user_row.get("exam_date")),
        ),
    )
    await call.answer()


@router.callback_query(TimerCb.filter())
async def cb_timer_action(
    call: CallbackQuery,
    callback_data: TimerCb,
    state: FSMContext,
    repo: Repository,
    settings: Settings,
) -> None:
    user_row = await ensure_user(repo, call.from_user, settings)
    action = callback_data.action

    if action == "toggle":
        new_state = not bool(user_row.get("reminder_enabled"))
        updated = await repo.set_reminder(call.from_user.id, enabled=new_state)
        if updated:
            await safe_edit_text(
                call,
                _format_timer_text(updated, settings.tz, settings.timezone_name),
                reply_markup=timer_keyboard(
                    enabled=bool(updated.get("reminder_enabled")),
                    has_exam_date=bool(updated.get("exam_date")),
                ),
            )
        await call.answer("🔔 Eslatma yoqildi" if new_state else "🔕 Eslatma o'chirildi")
        return

    if action == "set_time":
        parsed = parse_user_time((callback_data.value or "").replace("-", ":"))
        if parsed is None:
            await call.answer("Vaqt noto'g'ri.", show_alert=True)
            return
        updated = await repo.set_reminder(call.from_user.id, enabled=True, reminder_time=parsed)
        if updated:
            await safe_edit_text(
                call,
                _format_timer_text(updated, settings.tz, settings.timezone_name),
                reply_markup=timer_keyboard(
                    enabled=bool(updated.get("reminder_enabled")),
                    has_exam_date=bool(updated.get("exam_date")),
                ),
            )
        await call.answer(f"🕒 Eslatma vaqti {parsed} ga sozlandi")
        return

    if action == "clear_date":
        await repo.set_exam_date(call.from_user.id, None)
        updated = await repo.get_user(call.from_user.id) or user_row
        await safe_edit_text(
            call,
            _format_timer_text(updated, settings.tz, settings.timezone_name),
            reply_markup=timer_keyboard(
                enabled=bool(updated.get("reminder_enabled")),
                has_exam_date=False,
            ),
        )
        await call.answer("🗑 Imtihon sanasi tozalandi")
        return

    if action == "ask_time":
        await state.set_state(TimerStates.waiting_time)
        await safe_edit_text(
            call,
            "⌨️ <b>Eslatma vaqtini kiriting</b>\n\nMasalan: <code>07:30</code> yoki <code>21:00</code>",
            reply_markup=_cancel_kb(),
        )
        await call.answer()
        return

    if action == "ask_date":
        await state.set_state(TimerStates.waiting_exam_date)
        await safe_edit_text(
            call,
            "📅 <b>Imtihon sanasini kiriting</b>\n\n"
            "Format: <code>KK.OO.YYYY</code> (masalan: <code>25.05.2026</code>) "
            "yoki <code>YYYY-MM-DD</code>:",
            reply_markup=_cancel_kb(),
        )
        await call.answer()


@router.message(TimerStates.waiting_time)
async def fsm_receive_time(message: Message, state: FSMContext, repo: Repository, settings: Settings) -> None:
    parsed = parse_user_time(message.text or "")
    if parsed is None:
        await message.answer(
            "❌ Vaqt formati noto'g'ri. Iltimos, <code>20:00</code> ko'rinishida yuboring:",
            reply_markup=_cancel_kb(),
            parse_mode="HTML",
        )
        return
    await state.clear()
    await ensure_user(repo, message.from_user, settings)
    uid = message.from_user.id if message.from_user else 0
    updated = await repo.set_reminder(uid, enabled=True, reminder_time=parsed)
    if updated:
        await message.answer(
            f"✅ Eslatma vaqti <b>{parsed}</b> ga belgilandi va yoqildi!\n\n"
            + _format_timer_text(updated, settings.tz, settings.timezone_name),
            reply_markup=timer_keyboard(enabled=True, has_exam_date=bool(updated.get("exam_date"))),
            parse_mode="HTML",
        )


@router.message(TimerStates.waiting_exam_date)
async def fsm_receive_date(message: Message, state: FSMContext, repo: Repository, settings: Settings) -> None:
    parsed = parse_exam_date(message.text or "")
    if parsed is None:
        await message.answer(
            "❌ Sana formati noto'g'ri. Masalan: <code>25.05.2026</code> ko'rinishida kiriting:",
            reply_markup=_cancel_kb(),
            parse_mode="HTML",
        )
        return
    await state.clear()
    await ensure_user(repo, message.from_user, settings)
    uid = message.from_user.id if message.from_user else 0
    await repo.set_exam_date(uid, parsed.isoformat())
    updated = await repo.get_user(uid) or {}
    await message.answer(
        f"✅ Imtihon sanasi saqlandi!\n\n"
        + _format_timer_text(updated, settings.tz, settings.timezone_name),
        reply_markup=timer_keyboard(
            enabled=bool(updated.get("reminder_enabled")),
            has_exam_date=True,
        ),
        parse_mode="HTML",
    )
