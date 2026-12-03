"""Inline and reply keyboards for MilliyTest Bot."""

from __future__ import annotations

from typing import Any

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder

from bot.keyboards.callbacks import (
    MaterialCb,
    NavCb,
    PlanToggleCb,
    StatsCb,
    SubjectCb,
    TeacherCb,
    TimerCb,
    TopFilterCb,
    TopicCb,
    VoteCb,
)

TOPICS_PER_PAGE = 6

VOTE_LABELS = {
    "hard": "🔴 Qiyin",
    "medium": "🟡 O'rtacha",
    "easy": "🟢 Oson",
    "learned": "✅ O'zlashtirdim",
}


def main_reply_keyboard() -> ReplyKeyboardMarkup:
    """Persistent quick-access reply keyboard matching the bot's main flows."""
    kb = ReplyKeyboardBuilder()
    kb.row(
        KeyboardButton(text="📚 Fan va mavzular"),
        KeyboardButton(text="🔥 TOP-10 qiyin mavzular"),
    )
    kb.row(
        KeyboardButton(text="📊 Statistika"),
        KeyboardButton(text="📖 Darslik materiallari"),
    )
    kb.row(
        KeyboardButton(text="🗓 Tayyorlik rejasi"),
        KeyboardButton(text="⏰ Eslatma va taymer"),
    )
    kb.row(
        KeyboardButton(text="👨‍🏫 O'qituvchi paneli"),
        KeyboardButton(text="ℹ️ Loyiha haqida"),
    )
    return kb.as_markup(resize_keyboard=True)


def main_inline_keyboard(*, is_teacher_or_admin: bool = False) -> InlineKeyboardMarkup:
    """Primary inline dashboard menu."""
    b = InlineKeyboardBuilder()
    b.row(
        InlineKeyboardButton(text="📚 Fan tanlash & Ovoz berish", callback_data=NavCb(action="subjects").pack()),
    )
    b.row(
        InlineKeyboardButton(text="🔥 TOP-10 eng qiyin", callback_data=NavCb(action="top").pack()),
        InlineKeyboardButton(text="📊 Statistikam", callback_data=NavCb(action="stats").pack()),
    )
    b.row(
        InlineKeyboardButton(text="📖 Darsliklar", callback_data=NavCb(action="materials").pack()),
        InlineKeyboardButton(text="🗓 Shaxsiy reja", callback_data=NavCb(action="plan").pack()),
    )
    b.row(
        InlineKeyboardButton(text="⏰ Eslatma va taymer", callback_data=NavCb(action="timer").pack()),
        InlineKeyboardButton(text="👨‍🏫 O'qituvchi / Analitika", callback_data=NavCb(action="teacher").pack()),
    )
    if not is_teacher_or_admin:
        b.row(
            InlineKeyboardButton(text="ℹ️ MilliyTest Bot haqida", callback_data=NavCb(action="about").pack()),
        )
    else:
        b.row(
            InlineKeyboardButton(text="ℹ️ Loyiha sxemasi & Reja", callback_data=NavCb(action="about").pack()),
        )
    return b.as_markup()


def subjects_keyboard(subjects: list[dict[str, Any]], *, back_action: str = "home") -> InlineKeyboardMarkup:
    """List active subjects as 2-column buttons."""
    b = InlineKeyboardBuilder()
    buttons = [
        InlineKeyboardButton(
            text=f"{s['emoji']} {s['name']} ({s.get('topic_count', 0)})",
            callback_data=SubjectCb(subject_id=int(s["id"]), page=0).pack(),
        )
        for s in subjects
    ]
    for i in range(0, len(buttons), 2):
        b.row(*buttons[i : i + 2])
    b.row(InlineKeyboardButton(text="⬅️ Bosh menyu", callback_data=NavCb(action=back_action).pack()))
    return b.as_markup()


def topics_keyboard(
    subject_id: int,
    topics: list[dict[str, Any]],
    *,
    page: int = 0,
) -> InlineKeyboardMarkup:
    """Paginated topic list showing user's current status icon and hard vote count."""
    status_icon = {
        "hard": "🔴",
        "medium": "🟡",
        "easy": "🟢",
        "learned": "✅",
    }
    b = InlineKeyboardBuilder()
    total_pages = max(1, (len(topics) + TOPICS_PER_PAGE - 1) // TOPICS_PER_PAGE)
    safe_page = max(0, min(page, total_pages - 1))
    start = safe_page * TOPICS_PER_PAGE
    chunk = topics[start : start + TOPICS_PER_PAGE]

    for t in chunk:
        u_icon = status_icon.get(t.get("user_status") or "", "▫️")
        hard_c = int(t.get("hard_count", 0))
        badge = f" [{hard_c}🔴]" if hard_c > 0 else ""
        b.row(
            InlineKeyboardButton(
                text=f"{u_icon} {t['title']}{badge}",
                callback_data=TopicCb(topic_id=int(t["id"]), page=safe_page).pack(),
            )
        )

    if total_pages > 1:
        nav_row: list[InlineKeyboardButton] = []
        if safe_page > 0:
            nav_row.append(
                InlineKeyboardButton(
                    text="◀️ Oldingi",
                    callback_data=SubjectCb(subject_id=subject_id, page=safe_page - 1).pack(),
                )
            )
        nav_row.append(
            InlineKeyboardButton(
                text=f"{safe_page + 1}/{total_pages}",
                callback_data=SubjectCb(subject_id=subject_id, page=safe_page).pack(),
            )
        )
        if safe_page < total_pages - 1:
            nav_row.append(
                InlineKeyboardButton(
                    text="Keyingi ▶️",
                    callback_data=SubjectCb(subject_id=subject_id, page=safe_page + 1).pack(),
                )
            )
        b.row(*nav_row)

    b.row(
        InlineKeyboardButton(text="🔥 Shu fan TOP mavzulari", callback_data=TopFilterCb(scope="subj", subject_id=subject_id).pack()),
        InlineKeyboardButton(text="⬅️ Fanlar", callback_data=NavCb(action="subjects").pack()),
    )
    return b.as_markup()


def topic_detail_keyboard(
    topic: dict[str, Any],
    materials: list[dict[str, Any]],
    *,
    page: int = 0,
) -> InlineKeyboardMarkup:
    """Voting buttons + attached materials + study plan toggle."""
    b = InlineKeyboardBuilder()
    tid = int(topic["id"])
    cur = topic.get("user_status")

    def _lbl(key: str) -> str:
        base = VOTE_LABELS[key]
        return f"• {base} •" if cur == key else base

    b.row(
        InlineKeyboardButton(text=_lbl("hard"), callback_data=VoteCb(topic_id=tid, status="hard", page=page).pack()),
        InlineKeyboardButton(text=_lbl("medium"), callback_data=VoteCb(topic_id=tid, status="medium", page=page).pack()),
    )
    b.row(
        InlineKeyboardButton(text=_lbl("easy"), callback_data=VoteCb(topic_id=tid, status="easy", page=page).pack()),
        InlineKeyboardButton(text=_lbl("learned"), callback_data=VoteCb(topic_id=tid, status="learned", page=page).pack()),
    )

    if materials:
        b.row(
            InlineKeyboardButton(
                text=f"📖 Mavzu materiallari ({len(materials)})",
                callback_data=MaterialCb(action="topic", target_id=tid).pack(),
            )
        )

    in_plan = topic.get("in_plan_done") == 0
    plan_txt = "🗓 Rejadan olib tashlash / Bajarildi" if in_plan else "➕ Tayyorlik rejamga qo'shish"
    b.row(InlineKeyboardButton(text=plan_txt, callback_data=PlanToggleCb(topic_id=tid, from_view="topic").pack()))

    b.row(
        InlineKeyboardButton(text="⬅️ Mavzularga", callback_data=SubjectCb(subject_id=int(topic["subject_id"]), page=page).pack()),
        InlineKeyboardButton(text="🏠 Bosh menyu", callback_data=NavCb(action="home").pack()),
    )
    return b.as_markup()


def top_topics_keyboard(
    subjects: list[dict[str, Any]],
    *,
    active_scope: str = "all",
    active_subject_id: int = 0,
) -> InlineKeyboardMarkup:
    """Filter controls and PNG chart button for TOP-10 hard topics."""
    b = InlineKeyboardBuilder()
    b.row(
        InlineKeyboardButton(
            text="✅ Umumiy" if active_scope == "all" else "Umumiy",
            callback_data=TopFilterCb(scope="all").pack(),
        ),
        InlineKeyboardButton(
            text="✅ 7 kun" if active_scope == "7d" else "7 kun",
            callback_data=TopFilterCb(scope="7d").pack(),
        ),
        InlineKeyboardButton(
            text="✅ 30 kun" if active_scope == "30d" else "30 kun",
            callback_data=TopFilterCb(scope="30d").pack(),
        ),
    )
    subj_btns = [
        InlineKeyboardButton(
            text=f"{'✅ ' if active_scope == 'subj' and active_subject_id == int(s['id']) else ''}{s['emoji']} {s['name']}",
            callback_data=TopFilterCb(scope="subj", subject_id=int(s["id"])).pack(),
        )
        for s in subjects[:6]
    ]
    for i in range(0, len(subj_btns), 2):
        b.row(*subj_btns[i : i + 2])

    b.row(
        InlineKeyboardButton(
            text="🖼 Grafik rasm (PNG) yuklash",
            callback_data=TopFilterCb(scope=active_scope, subject_id=active_subject_id, chart=1).pack(),
        )
    )
    b.row(InlineKeyboardButton(text="⬅️ Bosh menyu", callback_data=NavCb(action="home").pack()))
    return b.as_markup()


def stats_keyboard(active_view: str = "personal") -> InlineKeyboardMarkup:
    """Switch between Personal, Weekly (7d), Monthly (30d) analytics and PNG charts."""
    b = InlineKeyboardBuilder()
    b.row(
        InlineKeyboardButton(
            text="✅ Shaxsiy" if active_view == "personal" else "👤 Shaxsiy",
            callback_data=StatsCb(view="personal").pack(),
        ),
        InlineKeyboardButton(
            text="✅ Haftalik" if active_view == "weekly" else "📅 Haftalik",
            callback_data=StatsCb(view="weekly").pack(),
        ),
        InlineKeyboardButton(
            text="✅ Oylik" if active_view == "monthly" else "🗓 Oylik",
            callback_data=StatsCb(view="monthly").pack(),
        ),
    )
    chart_map = {
        "personal": ("🖼 Shaxsiy grafik (PNG)", "c_personal"),
        "weekly": ("🖼 Haftalik grafik (PNG)", "c_weekly"),
        "monthly": ("🖼 Oylik grafik (PNG)", "c_monthly"),
    }
    label, target = chart_map.get(active_view, ("🖼 Grafik (PNG)", "c_personal"))
    b.row(InlineKeyboardButton(text=label, callback_data=StatsCb(view=target).pack()))
    b.row(
        InlineKeyboardButton(text="🗓 Tayyorlik rejam", callback_data=NavCb(action="plan").pack()),
        InlineKeyboardButton(text="⬅️ Bosh menyu", callback_data=NavCb(action="home").pack()),
    )
    return b.as_markup()


def materials_subjects_keyboard(subjects: list[dict[str, Any]]) -> InlineKeyboardMarkup:
    """Subject picker inside Darslik materiallari section."""
    b = InlineKeyboardBuilder()
    btns = [
        InlineKeyboardButton(
            text=f"{s['emoji']} {s['name']}",
            callback_data=MaterialCb(action="subject", target_id=int(s["id"])).pack(),
        )
        for s in subjects
    ]
    for i in range(0, len(btns), 2):
        b.row(*btns[i : i + 2])
    b.row(
        InlineKeyboardButton(text="🗓 Qiyin mavzular bo'yicha reja", callback_data=MaterialCb(action="plan").pack()),
        InlineKeyboardButton(text="⬅️ Bosh menyu", callback_data=NavCb(action="home").pack()),
    )
    return b.as_markup()


def topic_materials_keyboard(topic_id: int, subject_id: int, materials: list[dict[str, Any]]) -> InlineKeyboardMarkup:
    """Buttons for downloading/opening each material attached to a topic."""
    b = InlineKeyboardBuilder()
    type_icon = {"textbook": "📘", "pdf": "📄", "link": "🔗", "video": "🎬", "plan": "🗓"}
    for m in materials:
        icon = type_icon.get(m["material_type"], "📎")
        url = (m.get("url") or "").strip()
        if url.startswith(("http://", "https://")) and not m.get("telegram_file_id"):
            b.row(InlineKeyboardButton(text=f"{icon} {m['title']}", url=url))
        else:
            b.row(
                InlineKeyboardButton(
                    text=f"{icon} {m['title']}",
                    callback_data=MaterialCb(action="get", target_id=int(m["id"])).pack(),
                )
            )
    b.row(
        InlineKeyboardButton(text="⬅️ Mavzuga qaytish", callback_data=TopicCb(topic_id=topic_id).pack()),
        InlineKeyboardButton(text="📚 Fan materiallari", callback_data=MaterialCb(action="subject", target_id=subject_id).pack()),
    )
    return b.as_markup()


def timer_keyboard(*, enabled: bool, has_exam_date: bool) -> InlineKeyboardMarkup:
    """Reminder & calendar countdown controls."""
    b = InlineKeyboardBuilder()
    toggle_txt = "🔕 Eslatmani o'chirish" if enabled else "🔔 Kunlik eslatmani yoqish"
    b.row(InlineKeyboardButton(text=toggle_txt, callback_data=TimerCb(action="toggle").pack()))
    b.row(
        InlineKeyboardButton(text="🕗 08:00", callback_data=TimerCb(action="set_time", value="08-00").pack()),
        InlineKeyboardButton(text="🕕 18:00", callback_data=TimerCb(action="set_time", value="18-00").pack()),
        InlineKeyboardButton(text="🕗 20:00", callback_data=TimerCb(action="set_time", value="20-00").pack()),
        InlineKeyboardButton(text="🕘 21:30", callback_data=TimerCb(action="set_time", value="21-30").pack()),
    )
    b.row(
        InlineKeyboardButton(text="⌨️ Boshqa vaqt (HH:MM)", callback_data=TimerCb(action="ask_time").pack()),
        InlineKeyboardButton(text="📅 Imtihon sanasi kiritish", callback_data=TimerCb(action="ask_date").pack()),
    )
    if has_exam_date:
        b.row(InlineKeyboardButton(text="🗑 Imtihon sanasini tozalash", callback_data=TimerCb(action="clear_date").pack()))
    b.row(InlineKeyboardButton(text="⬅️ Bosh menyu", callback_data=NavCb(action="home").pack()))
    return b.as_markup()


def teacher_keyboard(*, role: str, is_admin: bool) -> InlineKeyboardMarkup:
    """Classroom analytics and content management controls."""
    b = InlineKeyboardBuilder()
    b.row(
        InlineKeyboardButton(text="📊 Zaif mavzular grafigi (PNG)", callback_data=TeacherCb(action="chart").pack()),
    )
    if role == "teacher" or is_admin:
        b.row(
            InlineKeyboardButton(text="➕ Yangi fan qo'shish", callback_data=TeacherCb(action="add_subj").pack()),
            InlineKeyboardButton(text="➕ Yangi mavzu qo'shish", callback_data=TeacherCb(action="add_topic").pack()),
        )
        b.row(
            InlineKeyboardButton(text="📎 Material / PDF biriktirish", callback_data=TeacherCb(action="add_mat").pack()),
        )
    if role != "teacher":
        b.row(
            InlineKeyboardButton(
                text="👨‍🏫 O'qituvchi rejimiga o'tish",
                callback_data=TeacherCb(action="set_role", extra="teacher").pack(),
            )
        )
    else:
        b.row(
            InlineKeyboardButton(
                text="🎓 O'quvchi rejimiga qaytish",
                callback_data=TeacherCb(action="set_role", extra="student").pack(),
            )
        )
    b.row(InlineKeyboardButton(text="⬅️ Bosh menyu", callback_data=NavCb(action="home").pack()))
    return b.as_markup()
