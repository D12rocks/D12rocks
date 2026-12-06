"""Xenogloss. Every day is an alien sigil. Commits are the ones that decode."""

from __future__ import annotations

import random

from .hud import add_background, draw_chrome
from .layout import geom_for
from .model import Calendar, footer_text
from .roll import Roll, prepare
from .svg import Svg, esc, num, rect

THEMES = {
    "dark": {
        "bg_top": "#1a140c",
        "bg_bottom": "#0c0a07",
        "bg_cx": "80%",
        "bg_cy": "20%",
        "frame": "#3f3424",
        "bracket": "#f5d0a9",
        "text": "#f8efe4",
        "muted": "#c4b09a",
        "accent": "#f0c48a",
        "live": "#f5d0a9",
        "rule": "#2c2418",
        "levels": ["#1c160f", "#6b4b2a", "#c4844a", "#f0c48a", "#fff7ed"],
        "ink": "#8a735c",
        "plate": "#f5d0a9",
    },
    "light": {
        "bg_top": "#fffaf3",
        "bg_bottom": "#f3e6d4",
        "bg_cx": "80%",
        "bg_cy": "0%",
        "frame": "#e6d3b8",
        "bracket": "#9a3412",
        "text": "#3f2a16",
        "muted": "#7c5c3e",
        "accent": "#9a3412",
        "live": "#c2410c",
        "rule": "#eadcc8",
        "levels": ["#f6ecdf", "#e7c9a4", "#d97706", "#9a3412", "#431407"],
        "ink": "#a88462",
        "plate": "#9a3412",
    },
}


def render(calendar: Calendar, theme_name: str, roll: Roll | None = None) -> str:
    stats = calendar.stats()
    theme, roll, mission = prepare(THEMES, "glyph", theme_name, roll, stats)
    geom = geom_for(calendar)
    columns = calendar.columns()
    svg = Svg()
    add_background(svg, f"glyph-{theme_name}", theme, geom.width, geom.height)
    _sigils(svg, geom, columns, theme, roll)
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
        f"Xenogloss decoder for {calendar.login}. {mission.ship}, {mission.stardate}. "
        f"{stats.active_days} signs read clear."
    )
    return svg.render(geom.width, geom.height, f"{calendar.login} xenogloss", desc)


def _sigil(x: float, y: float, size: float, seed: int, strokes: int) -> str:
    rng = random.Random(seed)
    margin = size * 0.22
    points = [
        (x + margin + rng.random() * (size - 2 * margin), y + margin + rng.random() * (size - 2 * margin))
        for _ in range(strokes)
    ]
    path = f"M {num(points[0][0])} {num(points[0][1])}"
    for px, py in points[1:]:
        path += f" L {num(px)} {num(py)}"
    return path


def _sigils(svg: Svg, geom, columns, theme: dict, roll: Roll) -> None:
    strokes = 3 + (roll.voice % 2)
    dur = roll.scale(3.4)
    for column in columns:
        for day in column:
            if day is None:
                continue
            x, y = geom.origin(day.week, day.weekday)
            seed = day.when.toordinal() * 13 + roll.day.toordinal() + strokes * 17
            path = _sigil(x, y, geom.cell, seed, strokes)
            begin = -((day.week * 0.04) % dur)
            if day.count:
                noun = "contribution" if day.count == 1 else "contributions"
                svg.el(
                    f"<g><title>{esc(day.date)} · {day.count} {noun}</title>"
                    + rect(x, y, geom.cell, geom.cell, fill=theme["levels"][day.level], rx=roll.cell_rx, opacity=0.9)
                    + "</g>"
                )
                color = theme["plate"]
                width = 1.4
            else:
                color = theme["ink"]
                width = 0.8
            svg.el(
                f'<path d="{path}" fill="none" stroke="{color}" stroke-width="{width}" '
                f'stroke-linecap="round" stroke-linejoin="round" pathLength="24" stroke-dasharray="24">'
                f'<animate attributeName="stroke-dashoffset" from="24" to="0" '
                f'dur="{num(dur)}s" begin="{num(begin)}s" repeatCount="indefinite"/>'
                f"</path>"
            )
