"""Start, help, main menu, and project overview handlers."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.config import Settings
from bot.db.models import Repository
from bot.handlers.common import can_manage_content, ensure_user, esc, safe_edit_text
from bot.keyboards.callbacks import NavCb
from bot.keyboards.menus import main_inline_keyboard, main_reply_keyboard

router = Router(name="start")


def _home_text(full_name: str, counts: dict[str, int]) -> str:
    return (
        f"👋 <b>Assalomu alaykum, {esc(full_name)}!</b>\n\n"
        "🎯 <b>MilliyTest Bot</b> — <i>\"Qaysi mavzu qiyin? Birgalikda aniqlaymiz\"</i>\n\n"
        "Bu bot Milliy sertifikat va attestatsiya imtihonlariga tayyorlanishda eng murakkab "
        "mavzularni jamoaviy ovoz berish orqali aniqlash, tayyor darslik materiallari va shaxsiy "
        "tayyorgarlik rejasini tuzishga yordam beradi.\n\n"
        f"📚 Fanlar: <b>{counts['subjects_count']}</b>  |  "
        f"📝 Mavzular: <b>{counts['topics_count']}</b>  |  "
        f"🗳 Ovozlar: <b>{counts['votes_count']}</b>  |  "
        f"📖 Materiallar: <b>{counts['materials_count']}</b>\n\n"
        "👇 Kerakli bo'limni tanlang:"
    )


def _about_text() -> str:
    return (
        "ℹ️ <b>MilliyTest Bot — Loyiha sxemasi va imkoniyatlari</b>\n\n"
        "📌 <b>Hal qilinadigan muammolar:</b>\n"
        "• Nimani o'rganishni bilmaslik va vaqt yetishmasligi\n"
        "• Mavzular ko'pligi va umumiy statistika yo'qligi\n"
        "• Darslik materiallarining tarqoqligi\n"
        "• Shaxsiy tayyorgarlik rejasi yo'qligi\n\n"
        "⚙️ <b>Ishlash prinsipi:</b>\n"
        "1️⃣ Fan tanlash → 2️⃣ Mavzu tanlash → 3️⃣ Qiyinlikka ovoz berish → "
        "4️⃣ TOP-10 ro'yxat, darslik materiali va shaxsiy reja\n\n"
        "🛠 <b>Texnologiyalar:</b>\n"
        "<code>Python • aiogram 3 • SQLite • Telegram Bot API • Pillow PNG charts</code>\n\n"
        "🚀 <b>Kelajakdagi rejalar (Roadmap):</b>\n"
        "• Yangi fanlar qo'shish (Kimyo, Biologiya, Tarix)\n"
        "• Mavzular kesimida mini-quiz testlar\n"
        "• O'qituvchi guruhlari va eksport hisobotlar"
    )


@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext, repo: Repository, settings: Settings) -> None:
    """Handle /start command and show main keyboard + inline dashboard."""
    await state.clear()
    user_row = await ensure_user(repo, message.from_user, settings)
    counts = await repo.get_platform_counts()
    is_mgr = can_manage_content(user_row, message.from_user.id if message.from_user else 0, settings)

    await message.answer(
        "MilliyTest Bot bosh menyusi faollashtirildi.",
        reply_markup=main_reply_keyboard(),
    )
    await message.answer(
        _home_text(user_row.get("full_name", "Do'stim"), counts),
        reply_markup=main_inline_keyboard(is_teacher_or_admin=is_mgr),
        parse_mode="HTML",
    )


@router.message(Command("help"))
@router.message(F.text == "ℹ️ Loyiha haqida")
async def cmd_about(message: Message, state: FSMContext, repo: Repository, settings: Settings) -> None:
    """Show project schema and usage instructions."""
    await state.clear()
    user_row = await ensure_user(repo, message.from_user, settings)
    is_mgr = can_manage_content(user_row, message.from_user.id if message.from_user else 0, settings)
    await message.answer(
        _about_text(),
        reply_markup=main_inline_keyboard(is_teacher_or_admin=is_mgr),
        parse_mode="HTML",
    )


@router.callback_query(NavCb.filter(F.action == "home"))
async def cb_home(call: CallbackQuery, state: FSMContext, repo: Repository, settings: Settings) -> None:
    """Return to inline main dashboard."""
    await state.clear()
    user_row = await ensure_user(repo, call.from_user, settings)
    counts = await repo.get_platform_counts()
    is_mgr = can_manage_content(user_row, call.from_user.id, settings)
    await safe_edit_text(
        call,
        _home_text(user_row.get("full_name", "Do'stim"), counts),
        reply_markup=main_inline_keyboard(is_teacher_or_admin=is_mgr),
    )
    await call.answer()


@router.callback_query(NavCb.filter(F.action == "about"))
async def cb_about(call: CallbackQuery, repo: Repository, settings: Settings) -> None:
    """Render project overview inline."""
    user_row = await ensure_user(repo, call.from_user, settings)
    is_mgr = can_manage_content(user_row, call.from_user.id, settings)
    await safe_edit_text(
        call,
        _about_text(),
        reply_markup=main_inline_keyboard(is_teacher_or_admin=is_mgr),
    )
    await call.answer()
