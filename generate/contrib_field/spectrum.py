"""The year as a spectrum analyzer. Each week is a bar; commit weeks are the peaks."""

from __future__ import annotations

import math

from .hud import add_background, draw_chrome
from .layout import geom_for
from .model import Calendar, footer_text
from .roll import Roll, prepare
from .svg import Svg, num, rect, text

THEMES = {
    "dark": {
        "bg_top": "#241808",
        "bg_bottom": "#100c06",
        "bg_cx": "50%",
        "bg_cy": "100%",
        "frame": "#4a3418",
        "bracket": "#fbbf24",
        "text": "#fff7e8",
        "muted": "#c4a574",
        "accent": "#fbbf24",
        "live": "#f59e0b",
        "rule": "#3a2a14",
        "levels": ["#2a2114", "#92400e", "#d97706", "#fbbf24", "#fffbeb"],
        "floor": "#3a2e1c",
        "playhead": "#fff7ed",
    },
    "light": {
        "bg_top": "#fffdf8",
        "bg_bottom": "#f6edd9",
        "bg_cx": "50%",
        "bg_cy": "100%",
        "frame": "#ead7b0",
        "bracket": "#b45309",
        "text": "#3f2a0a",
        "muted": "#8a6a32",
        "accent": "#b45309",
        "live": "#d97706",
        "rule": "#f0e0c0",
        "levels": ["#f3e6c8", "#fdba74", "#f59e0b", "#c2410c", "#7c2d12"],
        "floor": "#e7d3a4",
        "playhead": "#7c2d12",
    },
}

KICKER = "SPECTRUM"


def render(calendar: Calendar, theme_name: str, roll: Roll | None = None) -> str:
    stats = calendar.stats()
    theme, roll, mission = prepare(THEMES, "spectrum", theme_name, roll, stats)
    geom = geom_for(calendar)
    columns = calendar.columns()
    prefix = f"spectrum-{theme_name}"
    svg = Svg()
    add_background(svg, prefix, theme, geom.width, geom.height)
    _scale(svg, geom, theme)
    _bars(svg, geom, columns, theme, roll)
    _playhead(svg, geom, prefix, theme, roll)
    draw_chrome(
        svg,
        theme,
        geom,
        login=calendar.login,
        kicker=mission.kicker,
        stats=stats,
        columns=columns,
        footer=footer_text(stats),
        show_days=False,
        mission=mission,
    )
    desc = (
        f"Deep-space signal for {calendar.login}. {mission.ship}, {mission.stardate}. "
        f"{stats.total} on the carrier, peak {stats.peak_label}."
    )
    return svg.render(geom.width, geom.height, f"{calendar.login} deep signal", desc)


def _band(geom) -> tuple[float, float]:
    floor = geom.bottom - 6
    span = floor - (geom.top + 8)
    return floor, span


def _scale(svg: Svg, geom, theme: dict) -> None:
    floor, span = _band(geom)
    svg.el(
        f'<line x1="{num(geom.left)}" y1="{num(floor)}" x2="{num(geom.grid_right)}" y2="{num(floor)}" '
        f'stroke="{theme["floor"]}" stroke-width="1"/>'
    )
    for frac, label in ((0.0, "LOW"), (0.5, "MID"), (1.0, "PEAK")):
        y = floor - frac * span
        svg.el(
            f'<line x1="{num(geom.left)}" y1="{num(y)}" x2="{num(geom.grid_right)}" y2="{num(y)}" '
            f'stroke="{theme["floor"]}" stroke-width="1" opacity="0.45"/>'
        )
        svg.el(text(geom.left - 8, y, label, fill=theme["muted"], size=8, anchor="end", spacing=0.5))


def _bars(svg: Svg, geom, columns, theme: dict, roll: Roll) -> None:
    floor, span = _band(geom)
    totals = []
    for column in columns:
        totals.append(sum(day.count for day in column if day is not None))
    peak = max(totals) if totals else 0
    bar_w = max(3.0, geom.step_x * roll.bar_w)
    for index, total in enumerate(totals):
        if peak <= 0 or total <= 0:
            height = 4.0
            color = theme["levels"][0]
        else:
            amount = math.log1p(total) / math.log1p(peak)
            height = 8 + amount * (span - 8)
            if amount < 0.25:
                level = 1
            elif amount < 0.5:
                level = 2
            elif amount < 0.75:
                level = 3
            else:
                level = 4
            color = theme["levels"][level]
        x = geom.left + index * geom.step_x + (geom.step_x - bar_w) / 2
        y = floor - height
        lift = 5 if total else 3
        dur = roll.scale(1.35 + (index % 6) * 0.12)
        begin = -((index * 0.09) % dur)
        svg.el(
            f'<rect x="{num(x)}" y="{num(y)}" width="{num(bar_w)}" height="{num(height)}" '
            f'rx="1.4" fill="{color}">'
            f'<animate attributeName="y" values="{num(y)};{num(y - lift)};{num(y)}" '
            f'dur="{num(dur)}s" begin="{num(begin)}s" repeatCount="indefinite"/>'
            f'<animate attributeName="height" values="{num(height)};{num(height + lift)};{num(height)}" '
            f'dur="{num(dur)}s" begin="{num(begin)}s" repeatCount="indefinite"/>'
            f"</rect>"
        )


def _playhead(svg: Svg, geom, prefix: str, theme: dict, roll: Roll) -> None:
    floor, span = _band(geom)
    top = floor - span
    svg.defs(
        f'<linearGradient id="{prefix}-head" x1="0" y1="0" x2="1" y2="0">'
        f'<stop offset="0" stop-color="{theme["playhead"]}" stop-opacity="0"/>'
        f'<stop offset="1" stop-color="{theme["playhead"]}" stop-opacity="0.55"/>'
        f"</linearGradient>"
        f'<clipPath id="{prefix}-clip"><rect x="{num(geom.left)}" y="{num(top)}" '
        f'width="{num(geom.grid_right - geom.left)}" height="{num(span + 4)}"/></clipPath>'
    )
    start = geom.left - 28
    end = geom.grid_right + 8
    if roll.direction < 0:
        start, end = end, start
    svg.el(f'<g clip-path="url(#{prefix}-clip)">')
    svg.el(
        "<g>"
        f'<animateTransform attributeName="transform" type="translate" '
        f'from="{num(start)} {num(top)}" to="{num(end)} {num(top)}" '
        f'dur="{num(roll.scale(8))}s" repeatCount="indefinite"/>'
        f'<rect x="-24" y="0" width="24" height="{num(span)}" fill="url(#{prefix}-head)"/>'
        f'<rect x="0" y="0" width="1.4" height="{num(span)}" fill="{theme["playhead"]}" opacity="0.85"/>'
        "</g></g>"
    )
