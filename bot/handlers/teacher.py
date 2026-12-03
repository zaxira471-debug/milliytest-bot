"""Teacher classroom analytics and admin/teacher content management FSM handlers."""

from __future__ import annotations

from typing import Any

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from bot.config import Settings
from bot.db.models import Repository
from bot.handlers.common import can_manage_content, ensure_user, esc, safe_edit_text, send_png_bytes
from bot.keyboards.callbacks import NavCb, TeacherCb
from bot.keyboards.menus import teacher_keyboard
from bot.services.analytics import AnalyticsService
from bot.services.charts import render_top_topics_chart

router = Router(name="teacher")


class TeacherStates(StatesGroup):
    add_subject_name = State()
    add_subject_emoji = State()
    add_topic_title = State()
    add_topic_desc = State()
    add_mat_title = State()
    add_mat_content = State()


def _cancel_teacher_kb() -> Any:
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="❌ Bekor qilish", callback_data=NavCb(action="teacher").pack()))
    return kb.as_markup()


def _format_teacher_text(insights: dict[str, Any], *, role: str, is_admin: bool) -> str:
    ov = insights["overview"]
    mode_lbl = "👨‍🏫 O'qituvchi (boshqaruv faol)" if (role == "teacher" or is_admin) else "🎓 O'quvchi ko'rinishi"
    lines = [
        "👨‍🏫 <b>O'qituvchilar uchun analitika paneli</b>",
        f"Rejim: <b>{mode_lbl}</b>",
        "",
        f"👥 Jami foydalanuvchilar: <b>{ov.get('total_users', 0)}</b>  |  "
        f"🗳 Faol ovoz berganlar: <b>{ov.get('active_voters', 0)}</b>",
        f"📊 Jami ovozlar: <b>{ov.get('total_votes', 0)}</b>  |  "
        f"🔴 Qiyin: <b>{ov.get('total_hard_votes', 0)}</b>  |  "
        f"✅ O'zlashtirilgan: <b>{ov.get('total_learned_votes', 0)}</b>",
        "",
        "📉 <b>Eng zaif mavzular (Weak-topic insights):</b>",
    ]
    weak = insights["weak_topics"]
    if not weak:
        lines.append("<i>Hozircha qiyin deb belgilangan mavzular yo'q.</i>")
    else:
        for idx, item in enumerate(weak[:5], start=1):
            lines.append(
                f"{idx}. {esc(item['subject_emoji'])} <b>{esc(item['topic_title'])}</b> — "
                f"🔴 {item['hard_count']} ta ({item['hard_percent']}%)"
            )

    missing = insights["topics_without_materials"]
    if missing:
        lines.append("")
        lines.append("⚠️ <b>Material biriktirilmagan mavzular (tavsiya):</b>")
        for item in missing[:4]:
            lines.append(f"• {esc(item['subject_name'])}: {esc(item['topic_title'])}")

    return "\n".join(lines)


async def _show_teacher_panel(
    target: Message | CallbackQuery,
    repo: Repository,
    analytics: AnalyticsService,
    settings: Settings,
) -> None:
    tg_user = target.from_user
    user_row = await ensure_user(repo, tg_user, settings)
    uid = tg_user.id if tg_user else 0
    insights = await analytics.get_teacher_insights()
    role = user_row.get("role", "student")
    is_admin = uid in settings.admin_ids
    text = _format_teacher_text(insights, role=role, is_admin=is_admin)
    kb = teacher_keyboard(role=role, is_admin=is_admin)
    if isinstance(target, CallbackQuery):
        await safe_edit_text(target, text, reply_markup=kb)
    else:
        await target.answer(text, reply_markup=kb, parse_mode="HTML")


@router.message(Command("teacher"))
@router.message(F.text == "👨‍🏫 O'qituvchi paneli")
async def msg_teacher(
    message: Message,
    state: FSMContext,
    repo: Repository,
    analytics: AnalyticsService,
    settings: Settings,
) -> None:
    await state.clear()
    await _show_teacher_panel(message, repo, analytics, settings)


@router.callback_query(NavCb.filter(F.action == "teacher"))
async def cb_teacher_home(
    call: CallbackQuery,
    state: FSMContext,
    repo: Repository,
    analytics: AnalyticsService,
    settings: Settings,
) -> None:
    await state.clear()
    await _show_teacher_panel(call, repo, analytics, settings)
    await call.answer()


@router.callback_query(TeacherCb.filter())
async def cb_teacher_action(
    call: CallbackQuery,
    callback_data: TeacherCb,
    state: FSMContext,
    repo: Repository,
    analytics: AnalyticsService,
    settings: Settings,
) -> None:
    user_row = await ensure_user(repo, call.from_user, settings)
    action = callback_data.action
    is_mgr = can_manage_content(user_row, call.from_user.id, settings)

    if action == "set_role":
        new_role = "teacher" if callback_data.extra == "teacher" else "student"
        await repo.set_user_role(call.from_user.id, new_role)
        await _show_teacher_panel(call, repo, analytics, settings)
        await call.answer("👨‍🏫 O'qituvchi rejimi yoqildi" if new_role == "teacher" else "🎓 O'quvchi rejimi yoqildi")
        return

    if action == "chart":
        insights = await analytics.get_teacher_insights()
        png = render_top_topics_chart(insights["weak_topics"], title="O'qituvchi analitikasi - Zaif mavzular")
        if isinstance(call.message, Message):
            await send_png_bytes(
                call.message,
                png,
                filename="teacher_weak_topics.png",
                caption="👨‍🏫 <b>Sinf / guruh bo'yicha eng zaif mavzular grafigi</b>",
                reply_markup=teacher_keyboard(
                    role=user_row.get("role", "student"),
                    is_admin=call.from_user.id in settings.admin_ids,
                ),
            )
        await call.answer("🖼 Grafik yuborildi")
        return

    if not is_mgr:
        await call.answer("Avval O'qituvchi rejimiga o'ting.", show_alert=True)
        return

    if action == "add_subj":
        await state.set_state(TeacherStates.add_subject_name)
        await safe_edit_text(
            call,
            "➕ <b>Yangi fan qo'shish</b>\n\nFan nomini kiriting (masalan: <code>Kimyo</code>):",
            reply_markup=_cancel_teacher_kb(),
        )
        await call.answer()
        return

    if action == "add_topic":
        subjects = await repo.list_subjects()
        kb = InlineKeyboardBuilder()
        for s in subjects:
            kb.row(
                InlineKeyboardButton(
                    text=f"{s['emoji']} {s['name']}",
                    callback_data=TeacherCb(action="pick_subj_topic", target_id=int(s["id"])).pack(),
                )
            )
        kb.row(InlineKeyboardButton(text="⬅️ Orqaga", callback_data=NavCb(action="teacher").pack()))
        await safe_edit_text(
            call,
            "➕ <b>Yangi mavzu qo'shish</b>\n\nQaysi fanga mavzu qo'shmoqchisiz?",
            reply_markup=kb.as_markup(),
        )
        await call.answer()
        return

    if action == "pick_subj_topic":
        await state.update_data(subject_id=callback_data.target_id)
        await state.set_state(TeacherStates.add_topic_title)
        await safe_edit_text(
            call,
            "📝 <b>Mavzu nomini yozing</b>\n\nMasalan: <code>Oksidlanish-qaytarilish reaksiyalari</code>",
            reply_markup=_cancel_teacher_kb(),
        )
        await call.answer()
        return

    if action == "add_mat":
        subjects = await repo.list_subjects()
        kb = InlineKeyboardBuilder()
        for s in subjects:
            kb.row(
                InlineKeyboardButton(
                    text=f"{s['emoji']} {s['name']}",
                    callback_data=TeacherCb(action="pick_subj_mat", target_id=int(s["id"])).pack(),
                )
            )
        kb.row(InlineKeyboardButton(text="⬅️ Orqaga", callback_data=NavCb(action="teacher").pack()))
        await safe_edit_text(
            call,
            "📎 <b>Material / PDF biriktirish</b>\n\nAvval fanni tanlang:",
            reply_markup=kb.as_markup(),
        )
        await call.answer()
        return

    if action == "pick_subj_mat":
        topics = await repo.list_topics_by_subject(callback_data.target_id)
        kb = InlineKeyboardBuilder()
        for t in topics:
            kb.row(
                InlineKeyboardButton(
                    text=t["title"],
                    callback_data=TeacherCb(action="pick_topic_mat", target_id=int(t["id"])).pack(),
                )
            )
        kb.row(InlineKeyboardButton(text="⬅️ Orqaga", callback_data=TeacherCb(action="add_mat").pack()))
        await safe_edit_text(
            call,
            "📌 <b>Qaysi mavzuga material qo'shasiz?</b>",
            reply_markup=kb.as_markup(),
        )
        await call.answer()
        return

    if action == "pick_topic_mat":
        await state.update_data(topic_id=callback_data.target_id)
        await state.set_state(TeacherStates.add_mat_title)
        await safe_edit_text(
            call,
            "📖 <b>Material sarlavhasini kiriting</b>\n\nMasalan: <code>10-sinf darslik PDF qo'llanma</code>",
            reply_markup=_cancel_teacher_kb(),
        )
        await call.answer()


@router.message(TeacherStates.add_subject_name)
async def fsm_subject_name(message: Message, state: FSMContext) -> None:
    name = (message.text or "").strip()
    if len(name) < 2:
        await message.answer("Fan nomi kamida 2 ta harf bo'lsin:", reply_markup=_cancel_teacher_kb())
        return
    await state.update_data(subject_name=name)
    await state.set_state(TeacherStates.add_subject_emoji)
    await message.answer(
        "🎨 Fan uchun emoji yuboring (masalan: <code>🧪</code>, <code>🧬</code>, <code>🏛</code>):",
        reply_markup=_cancel_teacher_kb(),
        parse_mode="HTML",
    )


@router.message(TeacherStates.add_subject_emoji)
async def fsm_subject_emoji(
    message: Message,
    state: FSMContext,
    repo: Repository,
    analytics: AnalyticsService,
    settings: Settings,
) -> None:
    data = await state.get_data()
    emoji = (message.text or "📘").strip()[:4] or "📘"
    created = await repo.create_subject(name=data["subject_name"], emoji=emoji)
    await state.clear()
    await message.answer(
        f"✅ Yangi fan qo'shildi: {esc(created['emoji'])} <b>{esc(created['name'])}</b>",
        parse_mode="HTML",
    )
    await _show_teacher_panel(message, repo, analytics, settings)


@router.message(TeacherStates.add_topic_title)
async def fsm_topic_title(message: Message, state: FSMContext) -> None:
    title = (message.text or "").strip()
    if len(title) < 3:
        await message.answer("Mavzu nomi kamida 3 ta belgi bo'lsin:", reply_markup=_cancel_teacher_kb())
        return
    await state.update_data(topic_title=title)
    await state.set_state(TeacherStates.add_topic_desc)
    await message.answer(
        "💬 Mavzu bo'yicha qisqa izoh yozing (yoki <code>-</code> yuboring):",
        reply_markup=_cancel_teacher_kb(),
        parse_mode="HTML",
    )


@router.message(TeacherStates.add_topic_desc)
async def fsm_topic_desc(
    message: Message,
    state: FSMContext,
    repo: Repository,
    analytics: AnalyticsService,
    settings: Settings,
) -> None:
    data = await state.get_data()
    raw_desc = (message.text or "").strip()
    desc = "" if raw_desc == "-" else raw_desc
    created = await repo.create_topic(
        subject_id=int(data["subject_id"]),
        title=data["topic_title"],
        description=desc,
    )
    await state.clear()
    await message.answer(
        f"✅ Yangi mavzu qo'shildi: <b>{esc(created['title'])}</b>",
        parse_mode="HTML",
    )
    await _show_teacher_panel(message, repo, analytics, settings)


@router.message(TeacherStates.add_mat_title)
async def fsm_mat_title(message: Message, state: FSMContext) -> None:
    title = (message.text or "").strip()
    if len(title) < 2:
        await message.answer("Sarlavha kiriting:", reply_markup=_cancel_teacher_kb())
        return
    await state.update_data(mat_title=title)
    await state.set_state(TeacherStates.add_mat_content)
    await message.answer(
        "📎 Endi <b>PDF/hujjat fayl</b> yuboring yoki <b>havola (URL) / darslik betlari</b>ni yozing:",
        reply_markup=_cancel_teacher_kb(),
        parse_mode="HTML",
    )


@router.message(TeacherStates.add_mat_content)
async def fsm_mat_content(
    message: Message,
    state: FSMContext,
    repo: Repository,
    analytics: AnalyticsService,
    settings: Settings,
) -> None:
    data = await state.get_data()
    topic_id = int(data["topic_id"])
    title = data["mat_title"]
    uid = message.from_user.id if message.from_user else None

    if message.document is not None:
        await repo.add_material(
            topic_id=topic_id,
            title=title,
            material_type="pdf",
            telegram_file_id=message.document.file_id,
            description=message.caption or "",
            added_by=uid,
        )
    else:
        body = (message.text or "").strip()
        if not body:
            await message.answer(
                "❌ Iltimos, PDF hujjat yuboring yoki havola/matn kiriting:",
                reply_markup=_cancel_teacher_kb(),
            )
            return
        if body.startswith(("http://", "https://")):
            await repo.add_material(
                topic_id=topic_id,
                title=title,
                material_type="link",
                url=body,
                added_by=uid,
            )
        else:
            await repo.add_material(
                topic_id=topic_id,
                title=title,
                material_type="textbook",
                pages_hint=body[:80],
                description=body,
                added_by=uid,
            )

    await state.clear()
    await message.answer(f"✅ Material biriktirildi: <b>{esc(title)}</b>", parse_mode="HTML")
    await _show_teacher_panel(message, repo, analytics, settings)
