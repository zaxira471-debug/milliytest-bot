"""TOP-10 hardest topics ranking and PNG chart export handlers."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.config import Settings
from bot.db.models import Repository
from bot.handlers.common import ensure_user, esc, safe_edit_text, send_png_bytes
from bot.keyboards.callbacks import NavCb, TopFilterCb
from bot.keyboards.menus import top_topics_keyboard
from bot.services.analytics import AnalyticsService, make_bar
from bot.services.charts import render_top_topics_chart

router = Router(name="top_topics")


def _format_top_text(
    rows: list[dict],
    *,
    scope_label: str,
) -> str:
    lines = [
        f"🔥 <b>TOP-10 eng qiyin mavzular ({esc(scope_label)})</b>",
        "",
    ]
    if not rows:
        lines.append(
            "Hozircha bu bo'limda <b>\"🔴 Qiyin\"</b> ovozlari to'planmagan.\n"
            "📚 <i>Fan tanlash bo'limidan mavzularga ovoz berib reytingni boshlab bering!</i>"
        )
        return "\n".join(lines)

    medals = {1: "🥇", 2: "🥈", 3: "🥉"}
    for idx, row in enumerate(rows, start=1):
        prefix = medals.get(idx, f"<b>{idx}.</b>")
        lines.append(
            f"{prefix} {esc(row['subject_emoji'])} <b>{esc(row['topic_title'])}</b>\n"
            f"   <i>{esc(row['subject_name'])}</i> • 🔴 {row['hard_count']} ta ({row['hard_percent']}%) "
            f"{make_bar(row['hard_percent'], 6)} • 📖 {row['material_count']} material"
        )
    return "\n".join(lines)


async def _resolve_top_data(
    repo: Repository,
    analytics: AnalyticsService,
    *,
    scope: str,
    subject_id: int,
) -> tuple[list[dict], str]:
    if scope == "7d":
        return await analytics.get_top_hard_topics(days=7, limit=10), "Oxirgi 7 kun"
    if scope == "30d":
        return await analytics.get_top_hard_topics(days=30, limit=10), "Oxirgi 30 kun"
    if scope == "subj" and subject_id > 0:
        subj = await repo.get_subject(subject_id)
        label = subj["name"] if subj else "Tanlangan fan"
        return await analytics.get_top_hard_topics(subject_id=subject_id, limit=10), label
    return await analytics.get_top_hard_topics(limit=10), "Barcha fanlar"


@router.message(Command("top"))
@router.message(F.text == "🔥 TOP-10 qiyin mavzular")
async def msg_top_topics(
    message: Message,
    state: FSMContext,
    repo: Repository,
    analytics: AnalyticsService,
    settings: Settings,
) -> None:
    await state.clear()
    await ensure_user(repo, message.from_user, settings)
    subjects = await repo.list_subjects()
    rows, label = await _resolve_top_data(repo, analytics, scope="all", subject_id=0)
    await message.answer(
        _format_top_text(rows, scope_label=label),
        reply_markup=top_topics_keyboard(subjects, active_scope="all"),
        parse_mode="HTML",
    )


@router.callback_query(NavCb.filter(F.action == "top"))
async def cb_top_home(
    call: CallbackQuery,
    repo: Repository,
    analytics: AnalyticsService,
    settings: Settings,
) -> None:
    await ensure_user(repo, call.from_user, settings)
    subjects = await repo.list_subjects()
    rows, label = await _resolve_top_data(repo, analytics, scope="all", subject_id=0)
    await safe_edit_text(
        call,
        _format_top_text(rows, scope_label=label),
        reply_markup=top_topics_keyboard(subjects, active_scope="all"),
    )
    await call.answer()


@router.callback_query(TopFilterCb.filter())
async def cb_top_filter(
    call: CallbackQuery,
    callback_data: TopFilterCb,
    repo: Repository,
    analytics: AnalyticsService,
    settings: Settings,
) -> None:
    await ensure_user(repo, call.from_user, settings)
    subjects = await repo.list_subjects()
    rows, label = await _resolve_top_data(
        repo,
        analytics,
        scope=callback_data.scope,
        subject_id=callback_data.subject_id,
    )
    if callback_data.chart == 1:
        png = render_top_topics_chart(rows, title=f"TOP-10 eng qiyin mavzular ({label})")
        if isinstance(call.message, Message):
            await send_png_bytes(
                call.message,
                png,
                filename="top_topics.png",
                caption=f"🔥 <b>TOP-10 eng qiyin mavzular ({esc(label)})</b>",
                reply_markup=top_topics_keyboard(
                    subjects,
                    active_scope=callback_data.scope,
                    active_subject_id=callback_data.subject_id,
                ),
            )
        await call.answer("🖼 Grafik yuborildi!")
        return

    await safe_edit_text(
        call,
        _format_top_text(rows, scope_label=label),
        reply_markup=top_topics_keyboard(
            subjects,
            active_scope=callback_data.scope,
            active_subject_id=callback_data.subject_id,
        ),
    )
    await call.answer()
