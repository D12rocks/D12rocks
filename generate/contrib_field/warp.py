"""Hyperspace. Weekday lanes stream past, and commit days are the beacons."""

from __future__ import annotations

from .hud import add_background, draw_chrome
from .layout import geom_for
from .model import Calendar, footer_text
from .roll import Roll, prepare
from .svg import Svg, circle, esc, num

THEMES = {
    "dark": {
        "bg_top": "#10182e",
        "bg_bottom": "#070814",
        "bg_cx": "12%",
        "bg_cy": "50%",
        "frame": "#243056",
        "bracket": "#93c5fd",
        "text": "#e0e7ff",
        "muted": "#93a4c8",
        "accent": "#93c5fd",
        "live": "#bfdbfe",
        "rule": "#1e293b",
        "levels": ["#12182a", "#1e3a8a", "#3b82f6", "#93c5fd", "#eff6ff"],
        "lane": "#60a5fa",
        "star": "#dbeafe",
    },
    "light": {
        "bg_top": "#f8fbff",
        "bg_bottom": "#e4ecf8",
        "bg_cx": "12%",
        "bg_cy": "50%",
        "frame": "#c5d4ea",
        "bracket": "#1d4ed8",
        "text": "#0f172a",
        "muted": "#475569",
        "accent": "#1d4ed8",
        "live": "#1d4ed8",
        "rule": "#dbe4f0",
        "levels": ["#e8eef8", "#bfdbfe", "#60a5fa", "#1d4ed8", "#172554"],
        "lane": "#3b82f6",
        "star": "#1e3a8a",
    },
}


def render(calendar: Calendar, theme_name: str, roll: Roll | None = None) -> str:
    stats = calendar.stats()
    theme, roll, mission = prepare(THEMES, "warp", theme_name, roll, stats)
    geom = geom_for(calendar)
    columns = calendar.columns()
    svg = Svg()
    add_background(svg, f"warp-{theme_name}", theme, geom.width, geom.height)
    _lanes(svg, geom, theme, roll)
    _stars(svg, geom, columns, theme, roll)
    draw_chrome(
        svg,
        theme,
        geom,
        login=calendar.login,
        kicker=mission.kicker,
        stats=stats,
        columns=columns,
        footer=footer_text(stats),
        mission=mission,
    )
    desc = (
        f"Hyperspace lane for {calendar.login}. {mission.ship}, {mission.stardate}. "
        f"{stats.active_days} beacons, {stats.total} light-ticks."
    )
    return svg.render(geom.width, geom.height, f"{calendar.login} hyperspace", desc)


def _lanes(svg: Svg, geom, theme: dict, roll: Roll) -> None:
    end = "-96" if roll.direction > 0 else "96"
    for row in range(geom.rows):
        y = geom.row_center(row)
        dur = roll.scale(0.9 + row * 0.16)
        svg.el(
            f'<line x1="{num(geom.left)}" y1="{num(y)}" x2="{num(geom.grid_right)}" y2="{num(y)}" '
            f'stroke="{theme["lane"]}" stroke-width="1.2" stroke-dasharray="14 26" opacity="0.55">'
            f'<animate attributeName="stroke-dashoffset" from="0" to="{end}" '
            f'dur="{num(dur)}s" repeatCount="indefinite"/>'
            f"</line>"
        )


def _stars(svg: Svg, geom, columns, theme: dict, roll: Roll) -> None:
    for column in columns:
        for day in column:
            if day is None:
                continue
            cx, cy = geom.center(day.week, day.weekday)
            if day.count:
                length = 16 + day.level * 8
                x1 = cx - length if roll.direction > 0 else cx
                x2 = cx if roll.direction > 0 else cx + length
                noun = "contribution" if day.count == 1 else "contributions"
                svg.el(
                    f'<line x1="{num(x1)}" y1="{num(cy)}" x2="{num(x2)}" y2="{num(cy)}" '
                    f'stroke="{theme["levels"][day.level]}" stroke-width="1.6" opacity="0.85"/>'
                )
                svg.el(
                    f"<g><title>{esc(day.date)} · {day.count} {noun}</title>"
                    + circle(cx, cy, 2.2 + day.level * 0.45, fill=theme["levels"][day.level])
                    + "</g>"
                )
            else:
                svg.el(circle(cx, cy, 1.15, fill=theme["star"], opacity=0.55))
