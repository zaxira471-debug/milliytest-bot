"""Personal statistics, weekly/monthly activity charts, and personal study plan handlers."""

from __future__ import annotations

from typing import Any

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from bot.config import Settings
from bot.db.models import Repository
from bot.handlers.common import ensure_user, esc, safe_edit_text, send_png_bytes
from bot.keyboards.callbacks import MaterialCb, NavCb, StatsCb, TopicCb
from bot.keyboards.menus import stats_keyboard
from bot.services.analytics import AnalyticsService, make_bar
from bot.services.charts import render_activity_chart, render_personal_progress_chart

router = Router(name="stats")


def _format_personal_text(stats: dict[str, Any]) -> str:
    counts = stats["counts"]
    pct = stats["completion_pct"]
    days_left = stats["days_left"]
    lines = [
        "👤 <b>Shaxsiy statistika va tayyorgarlik</b>",
        "",
        f"📈 Umumiy tayyorgarlik: <b>{pct}%</b>",
        f"{make_bar(pct, 10)}",
        f"🗳 Baholangan mavzular: <b>{stats['voted_total']} / {stats['total_topics']}</b>",
        f"🔴 Qiyin: <b>{counts['hard']}</b>  |  🟡 O'rtacha: <b>{counts['medium']}</b>  |  "
        f"🟢 Oson: <b>{counts['easy']}</b>  |  ✅ O'zlashtirilgan: <b>{counts['learned']}</b>",
    ]
    if days_left is not None:
        if days_left >= 0:
            lines.append(f"📅 Imtihongacha: <b>{days_left} kun</b> ({esc(stats['exam_date'])})")
        else:
            lines.append(f"📅 Imtihon sanasi ({esc(stats['exam_date'])}) o'tgan.")

    lines.append("")
    lines.append("📚 <b>Fanlar kesimidagi progress:</b>")
    for s in stats["subject_breakdown"]:
        lines.append(
            f"• {esc(s['emoji'])} <b>{esc(s['name'])}</b>: {s['percent']}% "
            f"({s['done_count']}/{s['topic_count']}) • 🔴 {s['hard_count']}"
        )

    if stats["hard_topics"]:
        lines.append("")
        lines.append("🔥 <b>Siz qiynalayotgan mavzular:</b>")
        for idx, ht in enumerate(stats["hard_topics"][:5], start=1):
            lines.append(f"{idx}. {esc(ht['subject_emoji'])} {esc(ht['topic_title'])}")

    return "\n".join(lines)


def _format_period_text(activity: dict[str, Any]) -> str:
    days = activity["days"]
    totals = activity["totals"]
    title = "📅 Haftalik statistika (7 kun)" if days <= 7 else f"🗓 Oylik statistika ({days} kun)"
    lines = [
        f"<b>{title}</b>",
        "",
        f"🗳 Jami ovozlar: <b>{totals['total_votes']}</b>",
        f"🔴 Qiyin deb belgilanganlar: <b>{totals['hard_votes']}</b>",
        f"✅ Boshqa baholar: <b>{totals['other_votes']}</b>",
        "",
        "🔥 <b>Shu davrda eng ko'p qiyin deb topilgan mavzular:</b>",
    ]
    if not activity["top_topics"]:
        lines.append("<i>Bu davr uchun hali ovozlar yig'ilmagan.</i>")
    else:
        for idx, t in enumerate(activity["top_topics"], start=1):
            lines.append(
                f"{idx}. {esc(t['subject_emoji'])} <b>{esc(t['topic_title'])}</b> — "
                f"🔴 {t['hard_count']} ta ({t['hard_percent']}%)"
            )
    return "\n".join(lines)


def _format_plan_text(plan: dict[str, Any]) -> tuple[str, InlineKeyboardMarkup]:
    items = plan["items"]
    days_left = plan["days_left"]
    lines = ["🗓 <b>Shaxsiy tayyorlik rejasi</b>", ""]
    if days_left is not None and days_left >= 0:
        lines.append(f"⏳ Imtihongacha: <b>{days_left} kun</b>")

    if plan["source"] == "personal":
        lines.append("📌 <i>Siz belgilagan qiyin va rejadagi mavzular asosida tuzildi:</i>")
    else:
        lines.append("💡 <i>Sizda qiyin mavzu belgilanmagan — jamoa bo'yicha eng muhim mavzular tavsiya etildi:</i>")
    lines.append("")

    kb = InlineKeyboardBuilder()
    if not items:
        lines.append("Hozircha reja bo'sh.")
    else:
        for item in items:
            mat_note = f" | 📖 {item['first_material']}" if item.get("first_material") else ""
            lines.append(
                f"<b>{item['day_index']}-kun ({item['date']}):</b> "
                f"{esc(item['subject_emoji'])} <b>{esc(item['topic_title'])}</b>"
                f"<i>{esc(mat_note)}</i>"
            )
            kb.row(
                InlineKeyboardButton(
                    text=f"📌 {item['day_index']}-kun: {item['topic_title'][:28]}",
                    callback_data=TopicCb(topic_id=int(item["topic_id"])).pack(),
                )
            )
    kb.row(
        InlineKeyboardButton(text="📚 Fan tanlash", callback_data=NavCb(action="subjects").pack()),
        InlineKeyboardButton(text="🏠 Bosh menyu", callback_data=NavCb(action="home").pack()),
    )
    return "\n".join(lines), kb.as_markup()


@router.message(Command("stats"))
@router.message(F.text == "📊 Statistika")
async def msg_stats(
    message: Message,
    state: FSMContext,
    repo: Repository,
    analytics: AnalyticsService,
    settings: Settings,
) -> None:
    await state.clear()
    await ensure_user(repo, message.from_user, settings)
    uid = message.from_user.id if message.from_user else 0
    stats = await analytics.get_personal_stats(uid, settings.tz)
    await message.answer(
        _format_personal_text(stats),
        reply_markup=stats_keyboard("personal"),
        parse_mode="HTML",
    )


@router.callback_query(NavCb.filter(F.action == "stats"))
async def cb_stats_home(
    call: CallbackQuery,
    repo: Repository,
    analytics: AnalyticsService,
    settings: Settings,
) -> None:
    await ensure_user(repo, call.from_user, settings)
    stats = await analytics.get_personal_stats(call.from_user.id, settings.tz)
    await safe_edit_text(
        call,
        _format_personal_text(stats),
        reply_markup=stats_keyboard("personal"),
    )
    await call.answer()


@router.callback_query(StatsCb.filter())
async def cb_stats_switch(
    call: CallbackQuery,
    callback_data: StatsCb,
    repo: Repository,
    analytics: AnalyticsService,
    settings: Settings,
) -> None:
    user_row = await ensure_user(repo, call.from_user, settings)
    view = callback_data.view

    if view == "personal":
        stats = await analytics.get_personal_stats(call.from_user.id, settings.tz)
        await safe_edit_text(call, _format_personal_text(stats), reply_markup=stats_keyboard("personal"))
        await call.answer()
        return

    if view == "weekly":
        act = await analytics.get_period_activity(days=7, tz=settings.tz)
        await safe_edit_text(call, _format_period_text(act), reply_markup=stats_keyboard("weekly"))
        await call.answer()
        return

    if view == "monthly":
        act = await analytics.get_period_activity(days=30, tz=settings.tz)
        await safe_edit_text(call, _format_period_text(act), reply_markup=stats_keyboard("monthly"))
        await call.answer()
        return

    if isinstance(call.message, Message):
        if view == "c_personal":
            stats = await analytics.get_personal_stats(call.from_user.id, settings.tz)
            png = render_personal_progress_chart(stats, full_name=user_row.get("full_name", "O'quvchi"))
            await send_png_bytes(
                call.message,
                png,
                filename="personal_stats.png",
                caption="👤 <b>Shaxsiy tayyorgarlik grafigi</b>",
                reply_markup=stats_keyboard("personal"),
            )
        elif view == "c_weekly":
            act = await analytics.get_period_activity(days=7, tz=settings.tz)
            png = render_activity_chart(act, title="Haftalik statistika (7 kun)")
            await send_png_bytes(
                call.message,
                png,
                filename="weekly_stats.png",
                caption="📅 <b>Haftalik ovoz berish dinamikasi</b>",
                reply_markup=stats_keyboard("weekly"),
            )
        elif view == "c_monthly":
            act = await analytics.get_period_activity(days=30, tz=settings.tz)
            png = render_activity_chart(act, title="Oylik statistika (30 kun)")
            await send_png_bytes(
                call.message,
                png,
                filename="monthly_stats.png",
                caption="🗓 <b>Oylik ovoz berish dinamikasi</b>",
                reply_markup=stats_keyboard("monthly"),
            )
    await call.answer("🖼 Grafik yuborildi!")


@router.message(Command("plan"))
@router.message(F.text == "🗓 Tayyorlik rejasi")
async def msg_plan(
    message: Message,
    state: FSMContext,
    repo: Repository,
    analytics: AnalyticsService,
    settings: Settings,
) -> None:
    await state.clear()
    await ensure_user(repo, message.from_user, settings)
    uid = message.from_user.id if message.from_user else 0
    plan = await analytics.build_personal_study_plan(uid, settings.tz)
    text, kb = _format_plan_text(plan)
    await message.answer(text, reply_markup=kb, parse_mode="HTML")


@router.callback_query(NavCb.filter(F.action == "plan"))
@router.callback_query(MaterialCb.filter(F.action == "plan"))
async def cb_plan(
    call: CallbackQuery,
    repo: Repository,
    analytics: AnalyticsService,
    settings: Settings,
) -> None:
    await ensure_user(repo, call.from_user, settings)
    plan = await analytics.build_personal_study_plan(call.from_user.id, settings.tz)
    text, kb = _format_plan_text(plan)
    await safe_edit_text(call, text, reply_markup=kb)
    await call.answer()
