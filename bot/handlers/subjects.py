"""Subject selection, topic listing, difficulty voting, and topic detail handlers."""

from __future__ import annotations

from typing import Any

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.config import Settings
from bot.db.models import Repository
from bot.handlers.common import ensure_user, esc, safe_edit_text
from bot.keyboards.callbacks import NavCb, PlanToggleCb, SubjectCb, TopicCb, VoteCb
from bot.keyboards.menus import VOTE_LABELS, subjects_keyboard, topic_detail_keyboard, topics_keyboard
from bot.services.analytics import make_bar

router = Router(name="subjects")


def _format_topic_text(topic: dict[str, Any], materials: list[dict[str, Any]]) -> str:
    total = int(topic.get("total_votes", 0))
    hard = int(topic.get("hard_count", 0))
    medium = int(topic.get("medium_count", 0))
    easy = int(topic.get("easy_count", 0))
    learned = int(topic.get("learned_count", 0))
    hard_pct = round((hard / total) * 100) if total else 0
    cur = topic.get("user_status")
    user_label = VOTE_LABELS.get(cur, "Hali belgilanmagan")

    lines = [
        f"{esc(topic['subject_emoji'])} <b>{esc(topic['subject_name'])}</b>",
        f"📌 <b>{esc(topic['title'])}</b>",
    ]
    if topic.get("description"):
        lines.append(f"<i>{esc(topic['description'])}</i>")

    lines.extend(
        [
            "",
            f"📊 <b>Jamoa ovozlari ({total} ta):</b>",
            f"🔴 Qiyin: <b>{hard}</b> ({hard_pct}%)  {make_bar(hard_pct, 8)}",
            f"🟡 O'rtacha: <b>{medium}</b>  |  🟢 Oson: <b>{easy}</b>  |  ✅ O'zlashtirilgan: <b>{learned}</b>",
            "",
            f"🙋‍♂️ <b>Sizning holatingiz:</b> {user_label}",
            f"📖 <b>Biriktirilgan materiallar:</b> {len(materials)} ta",
            "",
            "👇 Qiyinlik darajasini tanlang:",
        ]
    )
    return "\n".join(lines)


async def _show_subjects(target: Message | CallbackQuery, repo: Repository) -> None:
    subjects = await repo.list_subjects()
    text = (
        "📚 <b>Fan tanlash va ovoz berish</b>\n\n"
        "Milliy sertifikat tayyorgarligi bo'yicha fanlardan birini tanlang. "
        "Mavzu ichida qiyinlik darajasiga ovoz berib, darslik materiallarini olishingiz mumkin:"
    )
    kb = subjects_keyboard(subjects)
    if isinstance(target, CallbackQuery):
        await safe_edit_text(target, text, reply_markup=kb)
    else:
        await target.answer(text, reply_markup=kb, parse_mode="HTML")


@router.message(Command("subjects"))
@router.message(F.text == "📚 Fan va mavzular")
async def msg_subjects(message: Message, state: FSMContext, repo: Repository, settings: Settings) -> None:
    await state.clear()
    await ensure_user(repo, message.from_user, settings)
    await _show_subjects(message, repo)


@router.callback_query(NavCb.filter(F.action == "subjects"))
async def cb_subjects(call: CallbackQuery, state: FSMContext, repo: Repository, settings: Settings) -> None:
    await state.clear()
    await ensure_user(repo, call.from_user, settings)
    await _show_subjects(call, repo)
    await call.answer()


@router.callback_query(SubjectCb.filter())
async def cb_subject_topics(
    call: CallbackQuery,
    callback_data: SubjectCb,
    repo: Repository,
    settings: Settings,
) -> None:
    await ensure_user(repo, call.from_user, settings)
    subj = await repo.get_subject(callback_data.subject_id)
    if subj is None:
        await call.answer("Fan topilmadi.", show_alert=True)
        return
    topics = await repo.list_topics_by_subject(callback_data.subject_id, user_id=call.from_user.id)
    text = (
        f"{esc(subj['emoji'])} <b>{esc(subj['name'])}</b>\n"
        f"<i>{esc(subj.get('description', ''))}</i>\n\n"
        f"Jami mavzular: <b>{len(topics)}</b> ta\n"
        "Belgilar: 🔴 Qiyin | 🟡 O'rtacha | 🟢 Oson | ✅ O'zlashtirilgan\n\n"
        "👇 Mavzuni tanlang:"
    )
    await safe_edit_text(
        call,
        text,
        reply_markup=topics_keyboard(callback_data.subject_id, topics, page=callback_data.page),
    )
    await call.answer()


@router.callback_query(TopicCb.filter())
async def cb_topic_detail(
    call: CallbackQuery,
    callback_data: TopicCb,
    repo: Repository,
    settings: Settings,
) -> None:
    await ensure_user(repo, call.from_user, settings)
    topic = await repo.get_topic_detail(callback_data.topic_id, user_id=call.from_user.id)
    if topic is None:
        await call.answer("Mavzu topilmadi.", show_alert=True)
        return
    materials = await repo.list_materials_for_topic(callback_data.topic_id)
    await safe_edit_text(
        call,
        _format_topic_text(topic, materials),
        reply_markup=topic_detail_keyboard(topic, materials, page=callback_data.page),
    )
    await call.answer()


@router.callback_query(VoteCb.filter())
async def cb_cast_vote(
    call: CallbackQuery,
    callback_data: VoteCb,
    repo: Repository,
    settings: Settings,
) -> None:
    await ensure_user(repo, call.from_user, settings)
    updated = await repo.cast_vote(call.from_user.id, callback_data.topic_id, callback_data.status)
    if updated is None:
        await call.answer("Mavzu topilmadi.", show_alert=True)
        return

    topic = await repo.get_topic_detail(callback_data.topic_id, user_id=call.from_user.id)
    materials = await repo.list_materials_for_topic(callback_data.topic_id)
    if topic is not None:
        await safe_edit_text(
            call,
            _format_topic_text(topic, materials),
            reply_markup=topic_detail_keyboard(topic, materials, page=callback_data.page),
        )

    toast = f"Tanlandi: {VOTE_LABELS.get(callback_data.status, callback_data.status)}"
    if callback_data.status == "hard":
        toast += " • Shaxsiy rejangizga qo'shildi!"
    await call.answer(toast)


@router.callback_query(PlanToggleCb.filter())
async def cb_toggle_plan(
    call: CallbackQuery,
    callback_data: PlanToggleCb,
    repo: Repository,
    settings: Settings,
) -> None:
    await ensure_user(repo, call.from_user, settings)
    active = await repo.toggle_study_plan_item(call.from_user.id, callback_data.topic_id)
    topic = await repo.get_topic_detail(callback_data.topic_id, user_id=call.from_user.id)
    materials = await repo.list_materials_for_topic(callback_data.topic_id)
    if topic is not None:
        await safe_edit_text(
            call,
            _format_topic_text(topic, materials),
            reply_markup=topic_detail_keyboard(topic, materials),
        )
    await call.answer("🗓 Shaxsiy rejangizga qo'shildi" if active else "✅ Rejada bajarildi / olib tashlandi")
