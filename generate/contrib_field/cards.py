"""Sci-fi stat cards drawn from the contribution calendar and public repo data."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, timedelta

from .hud import add_background, brackets
from .layout import WIDTH
from .model import MONTHS
from .roll import Roll, paint, resolve
from .svg import Svg, num, rect, text

THEMES = {
    "dark": {
        "bg_top": "#142033",
        "bg_bottom": "#07090f",
        "bg_cx": "50%",
        "bg_cy": "0%",
        "frame": "#24344a",
        "bracket": "#5eead4",
        "text": "#e7f6f2",
        "muted": "#8ea4b8",
        "accent": "#5eead4",
        "live": "#5eead4",
        "rule": "#1c3148",
        "track": "#132033",
    },
    "light": {
        "bg_top": "#fbfcfe",
        "bg_bottom": "#e6eef6",
        "bg_cx": "50%",
        "bg_cy": "0%",
        "frame": "#c5d4e4",
        "bracket": "#0f766e",
        "text": "#102033",
        "muted": "#5c6e84",
        "accent": "#0f766e",
        "live": "#0f766e",
        "rule": "#d5e1ec",
        "track": "#d5e2ee",
    },
}


@dataclass(frozen=True)
class Record:
    current: int
    longest: int
    longest_start: date | None
    longest_end: date | None
    active_days: int
    total: int
    year_total: int
    best_count: int
    best_date: date | None


def _parse(iso: str) -> date:
    year, month, day = (int(part) for part in iso.split("-"))
    return date(year, month, day)


def analyze(days: dict[str, int], as_of: date) -> Record:
    """Streaks as of a calendar date. Future empty days in the year are ignored."""
    counted = [( _parse(iso), count) for iso, count in days.items() if _parse(iso) <= as_of]
    counted.sort()
    by = dict(counted)
    longest = 0
    longest_start = longest_end = None
    run = 0
    run_start = None
    previous: date | None = None
    for current, count in counted:
        if count > 0 and previous is not None and (current - previous).days == 1:
            run += 1
        elif count > 0:
            run = 1
            run_start = current
        else:
            run = 0
        if count > 0 and run >= longest:
            longest = run
            longest_start = run_start
            longest_end = current
        previous = current if count > 0 else None
    cursor = as_of if by.get(as_of, 0) > 0 else as_of - timedelta(days=1)
    current_run = 0
    while by.get(cursor, 0) > 0:
        current_run += 1
        cursor -= timedelta(days=1)
    best_date = None
    best_count = 0
    for when, count in counted:
        if count >= best_count and count > 0:
            best_count = count
            best_date = when
    return Record(
        current=current_run,
        longest=longest,
        longest_start=longest_start,
        longest_end=longest_end,
        active_days=sum(1 for count in by.values() if count > 0),
        total=sum(by.values()),
        year_total=sum(count for when, count in by.items() if when.year == as_of.year),
        best_count=best_count,
        best_date=best_date,
    )


def _stamp(when: date | None) -> str:
    if when is None:
        return "—"
    return f"{MONTHS[when.month - 1]} {when.day}"


def _bytes(size: int) -> str:
    if size >= 1_000_000:
        return f"{size / 1_000_000:.1f} MB"
    if size >= 1_000:
        return f"{size / 1_000:.0f} KB"
    return str(size)


def _theme(name: str, roll: Roll | None) -> tuple[dict, Roll]:
    roll = resolve(roll)
    return paint(THEMES[name], roll.hue), roll


def _shell(svg: Svg, theme: dict, prefix: str, height: int, kicker: str, roll: Roll) -> None:
    add_background(svg, prefix, theme, WIDTH, height)
    brackets(svg, WIDTH, height, theme["bracket"])
    svg.el(
        f'<circle cx="28" cy="22" r="3.1" fill="{theme["live"]}">'
        f'<animate attributeName="opacity" values="1;0.25;1" dur="2.2s" repeatCount="indefinite"/>'
        f"</circle>"
    )
    svg.el(text(40, 22, "D12ROCKS", fill=theme["text"], size=12, spacing=1.5, weight=650))
    svg.el(text(150, 22, f"{roll.ship}  ·  {roll.stardate}", fill=theme["muted"], size=10, spacing=0.8))
    svg.el(text(WIDTH - 28, 22, kicker, fill=theme["accent"], size=11, anchor="end", spacing=1.6, weight=650))
    svg.el(f'<line x1="22" y1="36" x2="{WIDTH - 22}" y2="36" stroke="{theme["rule"]}" stroke-width="1"/>')


def _bar(svg: Svg, x: float, y: float, width: float, fill: str, delay: float) -> None:
    svg.el(
        f'<rect x="{num(x)}" y="{num(y)}" width="0" height="7" rx="3" fill="{fill}">'
        f'<animate attributeName="width" values="0;{num(width)};{num(width)}" keyTimes="0;0.4;1" '
        f'dur="4.2s" begin="{num(delay)}s" repeatCount="indefinite"/>'
        f"</rect>"
    )


def render_telemetry(profile: dict, theme_name: str, roll: Roll | None = None) -> str:
    theme, roll = _theme(theme_name, roll)
    record = analyze(profile["days"], roll.day)
    height = 176
    svg = Svg()
    _shell(svg, theme, f"telemetry-{theme_name}", height, "TELEMETRY", roll)
    cells = [
        ("THIS YEAR", record.year_total),
        ("ALL-TIME", record.total),
        ("COMMITS", profile["commits"]),
        ("PULL REQUESTS", profile["prs"]),
        ("ISSUES", profile["issues"]),
        ("REPOS", profile["repos"]),
        ("STARS", profile["stars"]),
        ("ACTIVE DAYS", record.active_days),
    ]
    peak = max(value for _, value in cells) or 1
    gap = 14
    cell_w = (WIDTH - 48 - gap * 3) / 4
    for index, (label, value) in enumerate(cells):
        column = index % 4
        row = index // 4
        x = 24 + column * (cell_w + gap)
        y = 58 + row * 54
        svg.el(text(x, y, label, fill=theme["muted"], size=9, spacing=1.1))
        svg.el(text(x, y + 18, str(value), fill=theme["text"], size=22, weight=650))
        svg.el(rect(x, y + 32, cell_w - 8, 7, fill=theme["track"], rx=3))
        span = max(8.0, (cell_w - 8) * (value / peak) ** 0.5)
        _bar(svg, x, y + 32, span, theme["accent"], index * 0.08)
    desc = (
        f"Ship telemetry for {roll.ship}. {record.total} contributions all-time, "
        f"{record.year_total} this year, {profile['commits']} commits."
    )
    return svg.render(WIDTH, height, "D12rocks ship telemetry", desc)


def render_streak(profile: dict, theme_name: str, roll: Roll | None = None) -> str:
    theme, roll = _theme(theme_name, roll)
    record = analyze(profile["days"], roll.day)
    height = 188
    svg = Svg()
    _shell(svg, theme, f"streak-{theme_name}", height, "STREAK", roll)
    svg.el(text(28, 58, "CURRENT", fill=theme["muted"], size=9, spacing=1.2))
    svg.el(text(28, 80, str(record.current), fill=theme["text"], size=28, weight=650))
    svg.el(text(78, 80, "DAYS", fill=theme["muted"], size=11, spacing=1.2))
    svg.el(text(220, 58, "LONGEST", fill=theme["muted"], size=9, spacing=1.2))
    svg.el(text(220, 80, str(record.longest), fill=theme["accent"], size=28, weight=650))
    span = "NONE"
    if record.longest_start and record.longest_end:
        span = f"{_stamp(record.longest_start)} – {_stamp(record.longest_end)} {record.longest_end.year}"
    svg.el(text(268, 80, span, fill=theme["text"], size=12, spacing=0.6))
    best = "—"
    if record.best_date:
        best = f"{record.best_count} ON {_stamp(record.best_date)} {record.best_date.year}"
    svg.el(text(28, 112, f"BEST DAY  {best}", fill=theme["muted"], size=11, spacing=0.6))
    svg.el(text(360, 112, f"ACTIVE DAYS  {record.active_days}", fill=theme["muted"], size=11, spacing=0.6))
    # Fuel gauge: current streak against the record.
    gauge_x, gauge_w = 560, 280
    svg.el(text(gauge_x, 58, "FUEL", fill=theme["muted"], size=9, spacing=1.4))
    svg.el(rect(gauge_x, 72, gauge_w, 14, fill=theme["track"], rx=7))
    ratio = 0 if record.longest <= 0 else record.current / record.longest
    _bar(svg, gauge_x, 75.5, max(0, (gauge_w - 8) * ratio), theme["accent"], 0.2)
    reserve = "IDLE" if record.current == 0 else f"{record.current} / {record.longest}"
    svg.el(text(gauge_x + gauge_w, 104, reserve, fill=theme["accent"], size=11, anchor="end", spacing=1.2))
    _spark(svg, theme, profile["days"], roll.day, 28, 136, WIDTH - 56, 28)
    desc = (
        f"Streak record for {roll.ship}. Current {record.current}, "
        f"longest {record.longest} ({span})."
    )
    return svg.render(WIDTH, height, "D12rocks streak record", desc)


def _spark(svg: Svg, theme: dict, days: dict[str, int], as_of: date, x: float, y: float, width: float, height: float) -> None:
    weeks = []
    cursor = as_of - timedelta(days=(as_of.weekday() + 1) % 7)
    for _ in range(18):
        total = 0
        for offset in range(7):
            total += days.get((cursor + timedelta(days=offset)).isoformat(), 0)
        weeks.append(total)
        cursor -= timedelta(days=7)
    weeks.reverse()
    peak = max(weeks) or 1
    slot = width / len(weeks)
    bar_w = max(4.0, slot - 4)
    for index, total in enumerate(weeks):
        bar_h = 3 if total == 0 else max(6.0, height * total / peak)
        bx = x + index * slot
        by = y + height - bar_h
        svg.el(rect(bx, by, bar_w, bar_h, fill=theme["accent"] if total else theme["track"], rx=1.5, opacity=0.95 if total else 0.8))


def render_languages(profile: dict, theme_name: str, roll: Roll | None = None) -> str:
    theme, roll = _theme(theme_name, roll)
    ranked = list(profile["languages"])[:6]
    total = sum(size for _, size in profile["languages"]) or 1
    height = 64 + max(1, len(ranked)) * 22
    svg = Svg()
    _shell(svg, theme, f"languages-{theme_name}", height, "LANGUAGES", roll)
    top = 56
    for index, (name, size) in enumerate(ranked):
        y = top + index * 22
        share = size / total
        svg.el(text(28, y, name.upper(), fill=theme["text"], size=11, spacing=0.4))
        svg.el(text(250, y, f"{share * 100:.1f}%", fill=theme["muted"], size=11))
        svg.el(text(330, y, _bytes(size), fill=theme["muted"], size=11))
        track_x = 420
        track_w = WIDTH - track_x - 28
        svg.el(rect(track_x, y - 5, track_w, 8, fill=theme["track"], rx=4))
        span = track_w * (math.log1p(size) / math.log1p(max(item[1] for item in ranked)))
        _bar(svg, track_x, y - 5, max(8, span), theme["accent"], index * 0.12)
    desc = f"Language mass aboard {roll.ship}. Top language {ranked[0][0] if ranked else 'none'}."
    return svg.render(WIDTH, height, "D12rocks languages", desc)


def render_cards(profile: dict, theme_name: str, roll: Roll | None = None) -> dict[str, str]:
    return {
        "telemetry": render_telemetry(profile, theme_name, roll),
        "streak": render_streak(profile, theme_name, roll),
        "languages": render_languages(profile, theme_name, roll),
    }
