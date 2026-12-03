"""Typed CallbackData definitions (compact <= 64 bytes)."""

from __future__ import annotations

from aiogram.filters.callback_data import CallbackData


class NavCb(CallbackData, prefix="nav"):
    action: str
    arg: str | None = None


class SubjectCb(CallbackData, prefix="subj"):
    subject_id: int
    page: int = 0


class TopicCb(CallbackData, prefix="topc"):
    topic_id: int
    page: int = 0


class VoteCb(CallbackData, prefix="vote"):
    topic_id: int
    status: str
    page: int = 0


class PlanToggleCb(CallbackData, prefix="plan"):
    topic_id: int
    from_view: str = "topic"


class TopFilterCb(CallbackData, prefix="topf"):
    scope: str  # all | 7d | 30d | subj
    subject_id: int = 0
    chart: int = 0


class StatsCb(CallbackData, prefix="stat"):
    view: str  # personal | weekly | monthly | c_personal | c_weekly | c_monthly


class MaterialCb(CallbackData, prefix="mat"):
    action: str  # subject | topic | get | plan
    target_id: int = 0


class TimerCb(CallbackData, prefix="timr"):
    action: str  # toggle | set_time | ask_time | ask_date | clear_date
    value: str | None = None


class TeacherCb(CallbackData, prefix="tchr"):
    action: str
    target_id: int = 0
    extra: str | None = None
