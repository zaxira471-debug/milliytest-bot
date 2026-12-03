"""Pillow PNG chart generators for TOP-10, weekly/monthly activity, and personal progress."""

from __future__ import annotations

import io
import re
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

FONT_REGULAR_PATHS = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
)
FONT_BOLD_PATHS = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
)

# Color palette matching the MilliyTest presentation cards (deep navy, slate, blue, coral, green)
BG_COLOR = (246, 248, 252)
CARD_BG = (255, 255, 255)
NAVY = (21, 52, 92)
BLUE = (47, 118, 210)
CORAL = (229, 83, 75)
GREEN = (34, 154, 96)
MUTED = (107, 119, 140)
GRID = (226, 232, 240)
BAR_TRACK = (234, 240, 248)


def _load_font(size: int, *, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = FONT_BOLD_PATHS if bold else FONT_REGULAR_PATHS
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _ascii_safe(text: str, max_len: int = 44) -> str:
    """Strip emoji characters that DejaVuSans lacks so PIL does not draw empty boxes."""
    cleaned = re.sub(r"[^\x20-\x7E\u0400-\u04FF\u02BB\u2018\u2019\u2013\u2014%№]", " ", text)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) > max_len:
        return cleaned[: max_len - 1].rstrip() + "..."
    return cleaned


def _to_png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def render_top_topics_chart(topics: list[dict[str, Any]], title: str = "TOP 10 eng qiyin mavzular") -> bytes:
    """Render horizontal bar chart PNG for hardest topics."""
    rows = topics[:10]
    width = 960
    height = max(360, 145 + len(rows) * 48)
    img = Image.new("RGB", (width, height), BG_COLOR)
    draw = ImageDraw.Draw(img)

    font_title = _load_font(26, bold=True)
    font_sub = _load_font(15)
    font_label = _load_font(16, bold=True)
    font_small = _load_font(14)

    # Header bar
    draw.rounded_rectangle((24, 20, width - 24, 96), radius=16, fill=NAVY)
    draw.text((48, 36), _ascii_safe(title, 60), fill=(255, 255, 255), font=font_title)
    draw.text(
        (48, 69),
        "MilliyTest Bot - Foydalanuvchilar ovozi asosida murakkab mavzular reytingi",
        fill=(199, 217, 240),
        font=font_sub,
    )

    # Card container
    draw.rounded_rectangle((24, 112, width - 24, height - 24), radius=16, fill=CARD_BG, outline=GRID, width=1)

    if not rows:
        draw.text(
            (width // 2 - 190, height // 2),
            "Hozircha yetarli ovoz to'planmagan",
            fill=MUTED,
            font=font_label,
        )
        return _to_png_bytes(img)

    max_votes = max(int(r.get("hard_count", 0)) for r in rows) or 1
    bar_x0 = 430
    bar_max_w = 410

    for idx, row in enumerate(rows):
        y = 136 + idx * 46
        rank = idx + 1
        subj = _ascii_safe(row.get("subject_name", ""), 18)
        topic = _ascii_safe(row.get("topic_title", ""), 32)
        hard = int(row.get("hard_count", 0))
        pct = int(row.get("hard_percent", 0))

        badge_color = CORAL if rank <= 3 else BLUE
        draw.rounded_rectangle((42, y, 72, y + 28), radius=8, fill=badge_color)
        draw.text((51 if rank < 10 else 47, y + 6), str(rank), fill=(255, 255, 255), font=font_small)

        draw.text((86, y + 1), topic, fill=NAVY, font=font_label)
        draw.text((86, y + 20), subj, fill=MUTED, font=font_small)

        draw.rounded_rectangle((bar_x0, y + 6, bar_x0 + bar_max_w, y + 24), radius=9, fill=BAR_TRACK)
        fill_w = max(14, int((hard / max_votes) * bar_max_w))
        draw.rounded_rectangle((bar_x0, y + 6, bar_x0 + fill_w, y + 24), radius=9, fill=badge_color)
        draw.text((bar_x0 + bar_max_w + 14, y + 6), f"{hard} ta ({pct}%)", fill=NAVY, font=font_small)

    return _to_png_bytes(img)


def render_activity_chart(activity: dict[str, Any], title: str | None = None) -> bytes:
    """Render vertical stacked/paired column chart for weekly or monthly vote dynamics."""
    days = int(activity.get("days", 7))
    series = activity.get("series", [])
    totals = activity.get("totals", {})

    width, height = 960, 520
    img = Image.new("RGB", (width, height), BG_COLOR)
    draw = ImageDraw.Draw(img)

    font_title = _load_font(25, bold=True)
    font_sub = _load_font(15)
    font_small = _load_font(13)

    chart_title = title or ("Haftalik statistika (7 kun)" if days <= 7 else f"Oylik statistika ({days} kun)")
    draw.rounded_rectangle((24, 20, width - 24, 96), radius=16, fill=NAVY)
    draw.text((48, 35), _ascii_safe(chart_title, 60), fill=(255, 255, 255), font=font_title)
    draw.text(
        (48, 68),
        f"Jami ovozlar: {totals.get('total_votes', 0)}  |  Qiyin deb belgilangan: {totals.get('hard_votes', 0)}",
        fill=(199, 217, 240),
        font=font_sub,
    )

    draw.rounded_rectangle((24, 112, width - 24, height - 24), radius=16, fill=CARD_BG, outline=GRID, width=1)

    # Legend
    draw.rectangle((660, 132, 676, 146), fill=CORAL)
    draw.text((684, 131), "Qiyin", fill=NAVY, font=font_small)
    draw.rectangle((750, 132, 766, 146), fill=BLUE)
    draw.text((774, 131), "Boshqa holatlar", fill=NAVY, font=font_small)

    plot_x0, plot_y0 = 76, 165
    plot_x1, plot_y1 = width - 56, height - 74
    max_val = max((int(x.get("total_votes", 0)) for x in series), default=0) or 1

    # Horizontal grid lines
    for step in range(5):
        gy = plot_y1 - int(((plot_y1 - plot_y0) * step) / 4)
        draw.line((plot_x0, gy, plot_x1, gy), fill=GRID, width=1)
        val = round((max_val * step) / 4)
        draw.text((38, gy - 8), str(val), fill=MUTED, font=font_small)

    if series:
        slot_w = (plot_x1 - plot_x0) / len(series)
        bar_w = max(8, min(38, int(slot_w * 0.62)))
        label_every = 1 if len(series) <= 10 else max(2, len(series) // 8)
        for i, item in enumerate(series):
            cx = int(plot_x0 + i * slot_w + slot_w / 2)
            x0 = cx - bar_w // 2
            x1 = cx + bar_w // 2
            hard = int(item.get("hard_votes", 0))
            other = int(item.get("other_votes", 0))
            total = hard + other

            if total > 0:
                total_h = max(4, int((total / max_val) * (plot_y1 - plot_y0)))
                hard_h = int((hard / max_val) * (plot_y1 - plot_y0)) if hard > 0 else 0
                y_top = plot_y1 - total_h
                draw.rounded_rectangle((x0, y_top, x1, plot_y1), radius=4, fill=BLUE)
                if hard_h > 0:
                    draw.rounded_rectangle((x0, plot_y1 - hard_h, x1, plot_y1), radius=4, fill=CORAL)

            if i % label_every == 0 or i == len(series) - 1:
                day_lbl = str(item.get("day", ""))[5:]  # MM-DD
                draw.text((cx - 18, plot_y1 + 10), day_lbl, fill=MUTED, font=font_small)

    return _to_png_bytes(img)


def render_personal_progress_chart(stats: dict[str, Any], full_name: str = "O'quvchi") -> bytes:
    """Render personal completion and per-subject progress bars PNG."""
    subjects = stats.get("subject_breakdown", [])[:8]
    width = 960
    height = max(380, 195 + len(subjects) * 44)
    img = Image.new("RGB", (width, height), BG_COLOR)
    draw = ImageDraw.Draw(img)

    font_title = _load_font(25, bold=True)
    font_sub = _load_font(15)
    font_label = _load_font(16, bold=True)
    font_small = _load_font(14)

    pct = int(stats.get("completion_pct", 0))
    counts = stats.get("counts", {})

    draw.rounded_rectangle((24, 20, width - 24, 96), radius=16, fill=NAVY)
    draw.text((48, 35), f"Shaxsiy statistika - {_ascii_safe(full_name, 30)}", fill=(255, 255, 255), font=font_title)
    draw.text(
        (48, 68),
        f"Umumiy o'zlashtirish: {pct}%  |  Qiyin: {counts.get('hard', 0)}  |  O'zlashtirilgan: {counts.get('learned', 0)}",
        fill=(199, 217, 240),
        font=font_sub,
    )

    draw.rounded_rectangle((24, 112, width - 24, height - 24), radius=16, fill=CARD_BG, outline=GRID, width=1)

    # Top overall completion bar
    draw.text((48, 130), f"Umumiy tayyorgarlik darajasi: {pct}%", fill=NAVY, font=font_label)
    draw.rounded_rectangle((48, 158, width - 48, 178), radius=10, fill=BAR_TRACK)
    if pct > 0:
        fill_w = max(18, int(((width - 96) * pct) / 100))
        draw.rounded_rectangle((48, 158, 48 + fill_w, 178), radius=10, fill=GREEN)

    for idx, subj in enumerate(subjects):
        y = 204 + idx * 42
        name = _ascii_safe(subj.get("name", ""), 26)
        s_pct = int(subj.get("percent", 0))
        hard_c = int(subj.get("hard_count", 0))
        done_c = int(subj.get("done_count", 0))
        total_c = int(subj.get("topic_count", 0))

        draw.text((48, y + 4), name, fill=NAVY, font=font_label)
        bx0, bx1 = 330, 740
        draw.rounded_rectangle((bx0, y + 6, bx1, y + 24), radius=9, fill=BAR_TRACK)
        if s_pct > 0:
            fw = max(12, int(((bx1 - bx0) * s_pct) / 100))
            draw.rounded_rectangle((bx0, y + 6, bx0 + fw, y + 24), radius=9, fill=BLUE)
        draw.text(
            (bx1 + 16, y + 5),
            f"{s_pct}% ({done_c}/{total_c}) | Qiyin: {hard_c}",
            fill=MUTED,
            font=font_small,
        )

    return _to_png_bytes(img)
