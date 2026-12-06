"""Hex rain locked to the contribution columns. Commit days stay lit; the rest decrypts forever."""

from __future__ import annotations

import random

from .hud import add_background, draw_chrome
from .layout import geom_for
from .model import Calendar, footer_text
from .roll import Roll, prepare
from .svg import Svg, circle, esc, num, rect

ALPHABETS = {
    "hex": "0123456789ABCDEF",
    "bin": "01",
    "sym": "{}[]<>/|+*#",
}

THEMES = {
    "dark": {
        "bg_top": "#063222",
        "bg_bottom": "#020705",
        "bg_cx": "50%",
        "bg_cy": "0%",
        "frame": "#143828",
        "bracket": "#5dffb0",
        "text": "#e7fff2",
        "muted": "#7dcaa0",
        "accent": "#5dffb0",
        "live": "#5dffb0",
        "rule": "#143828",
        "levels": ["#07140e", "#0d3b24", "#16a34a", "#4ade80", "#ecfdf5"],
        "cell_stroke": "#123524",
        "active_stroke": "#bbf7d0",
        "rain_dim": "#0b7a3e",
        "rain_mid": "#1fbf62",
        "rain_head": "#f0fff6",
        "rain_hot_dim": "#1fa85a",
        "rain_hot_mid": "#7dffa8",
    },
    "light": {
        "bg_top": "#fbfefb",
        "bg_bottom": "#e5f2e8",
        "bg_cx": "50%",
        "bg_cy": "0%",
        "frame": "#c5ddd0",
        "bracket": "#166534",
        "text": "#052e16",
        "muted": "#3f6b4e",
        "accent": "#166534",
        "live": "#16a34a",
        "rule": "#d3e8da",
        "levels": ["#e4f0e7", "#b7e4c7", "#4ade80", "#15803d", "#052e16"],
        "cell_stroke": "#b7d4c4",
        "active_stroke": "#052e16",
        "rain_dim": "#4e9a68",
        "rain_mid": "#166534",
        "rain_head": "#052e16",
        "rain_hot_dim": "#15803d",
        "rain_hot_mid": "#14532d",
    },
}

KICKER = "MATRIX RAIN"


def render(calendar: Calendar, theme_name: str, roll: Roll | None = None) -> str:
    stats = calendar.stats()
    theme, roll, mission = prepare(THEMES, "matrix", theme_name, roll, stats)
    geom = geom_for(calendar)
    columns = calendar.columns()
    prefix = f"matrix-{theme_name}"
    svg = Svg()
    add_background(svg, prefix, theme, geom.width, geom.height)
    _clip(svg, prefix, geom)
    _quiet_cells(svg, geom, columns, theme)
    _rain(svg, geom, columns, prefix, theme, roll)
    _outlines(svg, geom, columns, theme)
    _active_cells(svg, geom, columns, theme, roll.cell_rx)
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
        f"Quantum transmission for {calendar.login}. {mission.ship}, {mission.stardate}. "
        f"{stats.total} packets, {stats.active_days} carriers lit."
    )
    return svg.render(geom.width, geom.height, f"{calendar.login} q-transmit", desc)


def _clip(svg: Svg, prefix: str, geom) -> None:
    svg.defs(
        f'<clipPath id="{prefix}-clip">'
        f'<rect x="{num(geom.left - 2)}" y="{num(geom.top - 2)}" '
        f'width="{num(geom.grid_right - geom.left + 4)}" height="{num(geom.bottom - geom.top + 4)}" rx="4"/>'
        f"</clipPath>"
    )


def _quiet_cells(svg: Svg, geom, columns, theme: dict) -> None:
    for column in columns:
        for day in column:
            if day is None or day.count:
                continue
            x, y = geom.origin(day.week, day.weekday)
            svg.el(rect(x, y, geom.cell, geom.cell, fill=theme["levels"][0], rx=2))


def _outlines(svg: Svg, geom, columns, theme: dict) -> None:
    for column in columns:
        for day in column:
            if day is None or day.count:
                continue
            x, y = geom.origin(day.week, day.weekday)
            svg.el(
                rect(
                    x,
                    y,
                    geom.cell,
                    geom.cell,
                    fill="none",
                    stroke=theme["cell_stroke"],
                    sw=0.7,
                    rx=2,
                    opacity=0.9,
                )
            )


def _active_cells(svg: Svg, geom, columns, theme: dict, rx: float) -> None:
    for column in columns:
        for day in column:
            if day is None or not day.count:
                continue
            x, y = geom.origin(day.week, day.weekday)
            cx, cy = geom.center(day.week, day.weekday)
            color = theme["levels"][day.level]
            noun = "contribution" if day.count == 1 else "contributions"
            svg.el(circle(cx, cy, geom.cell * 0.78, fill=color, opacity=0.28))
            svg.el(
                f"<g><title>{esc(day.date)} · {day.count} {noun}</title>"
                + rect(
                    x,
                    y,
                    geom.cell,
                    geom.cell,
                    fill=color,
                    stroke=theme["active_stroke"],
                    sw=1.1,
                    rx=rx,
                )
                + "</g>"
            )


def _rain(svg: Svg, geom, columns, prefix: str, theme: dict, roll: Roll) -> None:
    step = 13.0
    window = geom.bottom - geom.top + 8
    count = int(window / step) + 3
    period = count * step
    svg.el(f'<g clip-path="url(#{prefix}-clip)">')
    for week in range(geom.cols):
        present = False
        if week < len(columns):
            present = any(day is not None for day in columns[week])
        if not present and week >= len(columns):
            continue
        cx = geom.left + week * geom.step_x + geom.step_x / 2
        rng = random.Random(roll.day.toordinal() * 1000 + week * 97)
        alphabet = ALPHABETS[roll.alphabet]
        stride = 6 + roll.voice * 2
        hot = rng.random() < 0.14 or week % stride == 0
        glyphs = [None if rng.random() < roll.matrix_gap else rng.choice(alphabet) for _ in range(count)]
        dur = roll.scale(3.4 + (week * 17 % 40) / 10)
        begin = -((week * 0.37) % dur)
        svg.el("<g>")
        svg.el(
            f'<animateTransform attributeName="transform" type="translate" '
            f'from="0 0" to="0 {num(period)}" dur="{num(dur)}s" begin="{num(begin)}s" '
            f'repeatCount="indefinite"/>'
        )
        _strip(svg, glyphs, cx, geom.top, step, theme, hot)
        _strip(svg, glyphs, cx, geom.top - period, step, theme, hot)
        svg.el("</g>")
    svg.el("</g>")


def _strip(svg: Svg, glyphs: list[str | None], x: float, y0: float, step: float, theme: dict, hot: bool) -> None:
    tspans = []
    last = len(glyphs) - 1
    for index, glyph in enumerate(glyphs):
        if not glyph:
            continue
        shade = index / max(last, 1)
        if shade > 0.9:
            color = theme["rain_head"]
            opacity = 1
        elif shade > 0.72:
            color = theme["rain_hot_mid"] if hot else theme["rain_mid"]
            opacity = 0.92
        else:
            color = theme["rain_hot_dim"] if hot else theme["rain_dim"]
            opacity = 0.45 + 0.4 * shade
        tspans.append(
            f'<tspan x="{num(x)}" y="{num(y0 + index * step)}" fill="{color}" opacity="{num(opacity)}">{esc(glyph)}</tspan>'
        )
    if not tspans:
        return
    svg.el(
        f'<text font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" '
        f'font-size="11" text-anchor="middle" dominant-baseline="middle">'
        + "".join(tspans)
        + "</text>"
    )
