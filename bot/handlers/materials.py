"""Textbook materials browser and file/link delivery handlers."""

from __future__ import annotations

from typing import Any

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from bot.config import Settings
from bot.db.models import Repository
from bot.handlers.common import ensure_user, esc, safe_edit_text
from bot.keyboards.callbacks import MaterialCb, NavCb
from bot.keyboards.menus import materials_subjects_keyboard, topic_materials_keyboard

router = Router(name="materials")

TYPE_BADGES = {
    "textbook": "📘 Darslik",
    "pdf": "📄 PDF fayl",
    "link": "🔗 Havola / Qo'llanma",
    "video": "🎬 Video dars",
    "plan": "🗓 Mashq rejasi",
}


def _format_topic_materials(topic: dict[str, Any], materials: list[dict[str, Any]]) -> str:
    lines = [
        f"📖 <b>Darslik materiallari</b>",
        f"{esc(topic['subject_emoji'])} {esc(topic['subject_name'])} → <b>{esc(topic['title'])}</b>",
        "",
    ]
    if not materials:
        lines.append("Hozircha bu mavzuga material biriktirilmagan. O'qituvchilar tez orada qo'shishadi.")
        return "\n".join(lines)

    for idx, m in enumerate(materials, start=1):
        badge = TYPE_BADGES.get(m["material_type"], "📎 Material")
        lines.append(f"<b>{idx}. {esc(m['title'])}</b> ({badge})")
        if m.get("pages_hint"):
            lines.append(f"   📄 Qism / betlar: <code>{esc(m['pages_hint'])}</code>")
        if m.get("description"):
            lines.append(f"   💬 {esc(m['description'])}")
        if m.get("url"):
            lines.append(f"   🌐 {esc(m['url'])}")
        lines.append("")
    return "\n".join(lines)


@router.message(Command("materials"))
@router.message(F.text == "📖 Darslik materiallari")
async def msg_materials(
    message: Message,
    state: FSMContext,
    repo: Repository,
    settings: Settings,
) -> None:
    await state.clear()
    await ensure_user(repo, message.from_user, settings)
    subjects = await repo.list_subjects()
    await message.answer(
        "📖 <b>Darslik materiallari bo'limi</b>\n\n"
        "Mavzu bo'yicha darslik betlari, PDF qo'llanmalar va foydali havolalarni olish uchun fanni tanlang:",
        reply_markup=materials_subjects_keyboard(subjects),
        parse_mode="HTML",
    )


@router.callback_query(NavCb.filter(F.action == "materials"))
async def cb_materials_home(call: CallbackQuery, repo: Repository, settings: Settings) -> None:
    await ensure_user(repo, call.from_user, settings)
    subjects = await repo.list_subjects()
    await safe_edit_text(
        call,
        "📖 <b>Darslik materiallari bo'limi</b>\n\nFanni tanlang:",
        reply_markup=materials_subjects_keyboard(subjects),
    )
    await call.answer()


@router.callback_query(MaterialCb.filter(F.action == "subject"))
async def cb_materials_by_subject(
    call: CallbackQuery,
    callback_data: MaterialCb,
    repo: Repository,
    settings: Settings,
) -> None:
    await ensure_user(repo, call.from_user, settings)
    subj = await repo.get_subject(callback_data.target_id)
    if subj is None:
        await call.answer("Fan topilmadi.", show_alert=True)
        return
    topics = await repo.list_topics_by_subject(callback_data.target_id, user_id=call.from_user.id)
    kb = InlineKeyboardBuilder()
    lines = [
        f"{esc(subj['emoji'])} <b>{esc(subj['name'])} — darslik materiallari</b>",
        "",
        "Materialini ko'rmoqchi bo'lgan mavzuni tanlang:",
    ]
    for t in topics:
        cnt = int(t.get("material_count", 0))
        kb.row(
            InlineKeyboardButton(
                text=f"📖 {t['title']} ({cnt})",
                callback_data=MaterialCb(action="topic", target_id=int(t["id"])).pack(),
            )
        )
    kb.row(InlineKeyboardButton(text="⬅️ Fanlar", callback_data=NavCb(action="materials").pack()))
    await safe_edit_text(call, "\n".join(lines), reply_markup=kb.as_markup())
    await call.answer()


@router.callback_query(MaterialCb.filter(F.action == "topic"))
async def cb_materials_by_topic(
    call: CallbackQuery,
    callback_data: MaterialCb,
    repo: Repository,
    settings: Settings,
) -> None:
    await ensure_user(repo, call.from_user, settings)
    topic = await repo.get_topic_detail(callback_data.target_id, user_id=call.from_user.id)
    if topic is None:
        await call.answer("Mavzu topilmadi.", show_alert=True)
        return
    materials = await repo.list_materials_for_topic(callback_data.target_id)
    await safe_edit_text(
        call,
        _format_topic_materials(topic, materials),
        reply_markup=topic_materials_keyboard(int(topic["id"]), int(topic["subject_id"]), materials),
    )
    await call.answer()


@router.callback_query(MaterialCb.filter(F.action == "get"))
async def cb_material_get(
    call: CallbackQuery,
    callback_data: MaterialCb,
    repo: Repository,
    settings: Settings,
) -> None:
    await ensure_user(repo, call.from_user, settings)
    mat = await repo.get_material(callback_data.target_id)
    if mat is None:
        await call.answer("Material topilmadi.", show_alert=True)
        return

    caption = (
        f"📖 <b>{esc(mat['title'])}</b>\n"
        f"{esc(mat['subject_emoji'])} {esc(mat['subject_name'])} • {esc(mat['topic_title'])}\n"
    )
    if mat.get("pages_hint"):
        caption += f"📄 Qism: <code>{esc(mat['pages_hint'])}</code>\n"
    if mat.get("description"):
        caption += f"\n{esc(mat['description'])}"

    if isinstance(call.message, Message):
        if mat.get("telegram_file_id"):
            await call.message.answer_document(
                document=mat["telegram_file_id"],
                caption=caption,
                parse_mode="HTML",
            )
        else:
            if mat.get("url"):
                caption += f"\n\n🔗 {esc(mat['url'])}"
            await call.message.answer(caption, parse_mode="HTML")
    await call.answer("📖 Material yuborildi")
