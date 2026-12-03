"""Integration tests feeding Telegram Updates through aiogram Dispatcher."""

from __future__ import annotations

from aiogram.types import CallbackQuery, Message, Update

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
from tests.conftest import tg_chat, tg_user


def test_all_callback_data_roundtrip_under_64_bytes() -> None:
    samples = [
        NavCb(action="home"),
        NavCb(action="subjects"),
        SubjectCb(subject_id=12),
        TopicCb(topic_id=99),
        VoteCb(topic_id=99, status="hard"),
        PlanToggleCb(topic_id=99),
        TopFilterCb(scope="all"),
        StatsCb(view="personal"),
        MaterialCb(action="plan"),
        TimerCb(action="ask_date"),
        TimerCb(action="set_time", value="08-00"),
        TeacherCb(action="add_subj"),
        TeacherCb(action="set_role", extra="teacher"),
    ]
    for cb in samples:
        packed = cb.pack()
        assert len(packed.encode("utf-8")) <= 64
        unpacked = type(cb).unpack(packed)
        assert unpacked == cb


def _msg_update(update_id: int, text: str, user_id: int = 1001, full_name: str = "Ali") -> Update:
    return Update(
        update_id=update_id,
        message=Message(
            message_id=update_id,
            date=1700000000,
            chat=tg_chat(user_id),
            from_user=tg_user(user_id, full_name),
            text=text,
        ),
    )


def _cb_update(update_id: int, data: str, user_id: int = 1001, full_name: str = "Ali") -> Update:
    return Update(
        update_id=update_id,
        callback_query=CallbackQuery(
            id=f"cb-{update_id}",
            from_user=tg_user(user_id, full_name),
            chat_instance="ci-1",
            data=data,
            message=Message(
                message_id=50,
                date=1700000000,
                chat=tg_chat(user_id),
                from_user=tg_user(user_id, full_name),
                text="placeholder",
            ),
        ),
    )


async def test_full_student_and_teacher_bot_flow(bot_harness) -> None:
    dp, bot, session, repo, analytics, settings = bot_harness

    # 1. /start initializes user and sends dashboard
    await dp.feed_update(bot, _msg_update(1, "/start"))
    send_calls = [c for c in session.calls if c.method_name == "sendMessage"]
    assert len(send_calls) >= 2
    assert "MilliyTest Bot" in send_calls[-1].payload["text"]

    # 2. Browse subjects -> pick first subject -> pick first topic -> vote hard
    await dp.feed_update(bot, _cb_update(2, NavCb(action="subjects").pack()))
    subjects = await repo.list_subjects()
    subj_id = subjects[0]["id"]
    await dp.feed_update(bot, _cb_update(3, SubjectCb(subject_id=subj_id, page=0).pack()))
    topics = await repo.list_topics_by_subject(subj_id)
    topic_id = topics[0]["id"]
    await dp.feed_update(bot, _cb_update(4, TopicCb(topic_id=topic_id, page=0).pack()))
    await dp.feed_update(bot, _cb_update(5, VoteCb(topic_id=topic_id, status="hard", page=0).pack()))

    detail = await repo.get_topic_detail(topic_id, user_id=1001)
    assert detail is not None
    assert detail["user_status"] == "hard"
    assert detail["hard_count"] == 1

    # 3. TOP-10 text & PNG chart
    await dp.feed_update(bot, _msg_update(6, "🔥 TOP-10 qiyin mavzular"))
    await dp.feed_update(bot, _cb_update(7, TopFilterCb(scope="all", chart=1).pack()))
    assert any(c.method_name == "sendPhoto" for c in session.calls)

    # 4. Personal, weekly, monthly stats & study plan
    await dp.feed_update(bot, _msg_update(8, "/stats"))
    await dp.feed_update(bot, _cb_update(9, StatsCb(view="weekly").pack()))
    await dp.feed_update(bot, _cb_update(10, StatsCb(view="monthly").pack()))
    await dp.feed_update(bot, _msg_update(11, "/plan"))

    # 5. Timer FSM: ask exam date -> send DD.MM.YYYY -> set preset time
    await dp.feed_update(bot, _cb_update(12, TimerCb(action="ask_date").pack()))
    await dp.feed_update(bot, _msg_update(13, "25.06.2026"))
    user_after_date = await repo.get_user(1001)
    assert user_after_date is not None
    assert user_after_date["exam_date"] == "2026-06-25"

    await dp.feed_update(bot, _cb_update(14, TimerCb(action="set_time", value="08-00").pack()))
    user_after_time = await repo.get_user(1001)
    assert user_after_time["reminder_time"] == "08:00"
    assert user_after_time["reminder_enabled"] == 1

    # 6. Teacher mode: switch role and add a new topic via FSM
    await dp.feed_update(bot, _cb_update(15, TeacherCb(action="set_role", extra="teacher").pack()))
    await dp.feed_update(bot, _cb_update(16, TeacherCb(action="pick_subj_topic", target_id=subj_id).pack()))
    await dp.feed_update(bot, _msg_update(17, "Vektorlar va skalyar ko'paytma"))
    await dp.feed_update(bot, _msg_update(18, "Geometriya vektor masalalari"))

    topics_after = await repo.list_topics_by_subject(subj_id)
    assert any(t["title"] == "Vektorlar va skalyar ko'paytma" for t in topics_after)
