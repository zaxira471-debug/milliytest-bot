"""Configuration loader for MilliyTest Bot."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv


def _parse_admin_ids(raw: str) -> tuple[int, ...]:
    ids: list[int] = []
    for chunk in raw.split(","):
        piece = chunk.strip()
        if not piece:
            continue
        if piece.lstrip("-").isdigit():
            ids.append(int(piece))
    return tuple(dict.fromkeys(ids))


@dataclass(frozen=True)
class Settings:
    """Runtime settings parsed from environment variables."""

    bot_token: str
    admin_ids: tuple[int, ...]
    db_path: Path
    timezone_name: str
    default_reminder_time: str
    reminder_poll_seconds: int = 30

    @property
    def tz(self) -> ZoneInfo:
        """Return configured ZoneInfo instance."""
        return ZoneInfo(self.timezone_name)


def load_settings(env_file: str | Path | None = None, *, require_token: bool = True) -> Settings:
    """Load settings from `.env` and process environment."""
    if env_file is not None:
        load_dotenv(env_file, override=False)
    else:
        load_dotenv(override=False)

    token = os.getenv("BOT_TOKEN", "").strip()
    if require_token and (not token or token == "1234567890:YOUR_TELEGRAM_BOT_TOKEN_HERE"):
        raise ValueError(
            "BOT_TOKEN topilmadi. `.env.example` faylidan `.env` yarating va "
            "@BotFather bergan tokenni kiriting."
        )

    db_raw = os.getenv("DB_PATH", "data/milliytest.db").strip() or "data/milliytest.db"
    tz_name = os.getenv("TIMEZONE", "Asia/Tashkent").strip() or "Asia/Tashkent"
    # Validate timezone immediately so invalid config fails fast.
    ZoneInfo(tz_name)

    default_rem = os.getenv("DEFAULT_REMINDER_TIME", "20:00").strip() or "20:00"
    poll_raw = os.getenv("REMINDER_POLL_SECONDS", "30").strip()
    poll_sec = max(5, int(poll_raw)) if poll_raw.isdigit() else 30

    return Settings(
        bot_token=token,
        admin_ids=_parse_admin_ids(os.getenv("ADMIN_IDS", "")),
        db_path=Path(db_raw),
        timezone_name=tz_name,
        default_reminder_time=default_rem,
        reminder_poll_seconds=poll_sec,
    )
