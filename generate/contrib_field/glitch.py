"""The contribution grid as a frame buffer that tears, then locks the real commits back in place."""

from __future__ import annotations

from .hud import add_background, draw_chrome
from .layout import geom_for
from .model import Calendar, footer_text
from .svg import Svg, esc, num, rect

THEMES = {
    "dark": {
        "bg_top": "#14141c",
        "bg_bottom": "#09090d",
        "bg_cx": "50%",
        "bg_cy": "0%",
        "frame": "#2c2c3a",
        "bracket": "#7dd3fc",
        "text": "#f4f4f5",
        "muted": "#a1a1aa",
        "accent": "#e4e4e7",
        "live": "#f472b6",
        "rule": "#27272a",
        "levels": ["#18181b", "#3f3f46", "#a1a1aa", "#e4e4e7", "#fafafa"],
        "empty_stroke": "#27272a",
        "active_stroke": "#fafafa",
        "magenta": "#fb37b0",
        "cyan": "#22d3ee",
    },
    "light": {
        "bg_top": "#fafafa",
        "bg_bottom": "#ececf1",
        "bg_cx": "50%",
        "bg_cy": "0%",
        "frame": "#d4d4d8",
        "bracket": "#0e7490",
        "text": "#18181b",
        "muted": "#71717a",
        "accent": "#18181b",
        "live": "#db2777",
        "rule": "#e4e4e7",
        "levels": ["#f4f4f5", "#d4d4d8", "#a1a1aa", "#52525b", "#18181b"],
        "empty_stroke": "#d4d4d8",
        "active_stroke": "#18181b",
        "magenta": "#db2777",
        "cyan": "#0891b2",
    },
}

KICKER = "GLITCH FIELD"
# A long hold, then a short tear, so the calendar stays readable.
JITTER = "0 0;0 0;6 0;-5 0;0 0;3 0;0 0"
JITTER_TIMES = "0;0.62;0.66;0.7;0.76;0.82;1"


def render(calendar: Calendar, theme_name: str) -> str:
    theme = THEMES[theme_name]
    geom = geom_for(calendar)
    columns = calendar.columns()
    stats = calendar.stats()
    svg = Svg()
    add_background(svg, f"glitch-{theme_name}", theme, geom.width, geom.height)
    _shifted_rows(svg, geom, columns, theme, dx=4, color=theme["magenta"], opacity=0.38, phase=0.0)
    _shifted_rows(svg, geom, columns, theme, dx=-4, color=theme["cyan"], opacity=0.38, phase=0.04)
    _main_rows(svg, geom, columns, theme)
    _stable_commits(svg, geom, columns, theme)
    _slice(svg, geom, theme)
    draw_chrome(
        svg,
        theme,
        geom,
        login=calendar.login,
        kicker=KICKER,
        stats=stats,
        columns=columns,
        footer=footer_text(stats),
    )
    desc = (
        f"Glitch field of {calendar.login}'s GitHub contributions. "
        f"The frame tears and the {stats.active_days} commit days lock back into place."
    )
    return svg.render(geom.width, geom.height, f"{calendar.login} glitch field", desc)


def _rows(columns) -> list[list]:
    rows: list[list] = [[] for _ in range(7)]
    for column in columns:
        for day in column:
            if day is not None:
                rows[day.weekday].append(day)
    return rows


def _jitter(begin: float) -> str:
    return (
        f'<animateTransform attributeName="transform" type="translate" values="{JITTER}" '
        f'keyTimes="{JITTER_TIMES}" calcMode="discrete" dur="2.8s" begin="{num(begin)}s" '
        f'repeatCount="indefinite"/>'
    )


def _shifted_rows(svg: Svg, geom, columns, theme: dict, dx: float, color: str, opacity: float, phase: float) -> None:
    # The chromatic copy keeps its offset while it shears with the tear.
    shifts = []
    for part in JITTER.split(";"):
        jx = float(part.split()[0])
        shifts.append(f"{num(dx + jx)} 0")
    value_attr = ";".join(shifts)
    for row_index, row in enumerate(_rows(columns)):
        if not row:
            continue
        svg.el("<g>")
        svg.el(
            f'<animateTransform attributeName="transform" type="translate" values="{value_attr}" '
            f'keyTimes="{JITTER_TIMES}" calcMode="discrete" dur="2.8s" '
            f'begin="{num(-(row_index * 0.05 + phase))}s" repeatCount="indefinite"/>'
        )
        for day in row:
            x, y = geom.origin(day.week, day.weekday)
            svg.el(rect(x, y, geom.cell, geom.cell, fill=color, opacity=opacity, rx=2))
        svg.el("</g>")


def _main_rows(svg: Svg, geom, columns, theme: dict) -> None:
    for row_index, row in enumerate(_rows(columns)):
        if not row:
            continue
        svg.el("<g>")
        svg.el(_jitter(-(row_index * 0.05)))
        for day in row:
            x, y = geom.origin(day.week, day.weekday)
            svg.el(
                rect(
                    x,
                    y,
                    geom.cell,
                    geom.cell,
                    fill=theme["levels"][day.level],
                    stroke=theme["empty_stroke"] if not day.level else theme["active_stroke"],
                    sw=0.7,
                    rx=2,
                )
            )
        svg.el("</g>")


def _stable_commits(svg: Svg, geom, columns, theme: dict) -> None:
    for column in columns:
        for day in column:
            if day is None or not day.count:
                continue
            x, y = geom.origin(day.week, day.weekday)
            noun = "contribution" if day.count == 1 else "contributions"
            svg.el(
                f"<g><title>{esc(day.date)} · {day.count} {noun}</title>"
                + rect(
                    x,
                    y,
                    geom.cell,
                    geom.cell,
                    fill=theme["levels"][day.level],
                    stroke=theme["active_stroke"],
                    sw=1.3,
                    rx=2.2,
                )
                + "</g>"
            )


def _slice(svg: Svg, geom, theme: dict) -> None:
    svg.el(
        f'<rect x="18" y="{num((geom.top + geom.bottom) / 2)}" width="{geom.width - 36}" height="2" '
        f'fill="{theme["magenta"]}" opacity="0">'
        f'<animate attributeName="opacity" values="0;0;0.75;0;0" keyTimes="0;0.64;0.68;0.74;1" '
        f'dur="2.8s" repeatCount="indefinite"/>'
        f"</rect>"
    )
