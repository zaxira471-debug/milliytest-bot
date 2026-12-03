"""Router registry for MilliyTest Bot."""

from aiogram import Router

from bot.handlers import materials, reminders, start, stats, subjects, teacher, top_topics


def build_root_router() -> Router:
    """Assemble and return the root router with all feature sub-routers."""
    root = Router(name="milliytest_root")
    root.include_routers(
        start.router,
        subjects.router,
        top_topics.router,
        stats.router,
        materials.router,
        reminders.router,
        teacher.router,
    )
    return root
