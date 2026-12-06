"""A range sweep across the year. Commit days are contacts that ping as the beam crosses them."""

from __future__ import annotations

from .hud import add_background, draw_chrome
from .layout import geom_for
from .model import Calendar, footer_text
from .roll import Roll, prepare
from .svg import Svg, circle, esc, num, rect

THEMES = {
    "dark": {
        "bg_top": "#0d3144",
        "bg_bottom": "#041018",
        "bg_cx": "8%",
        "bg_cy": "55%",
        "frame": "#16445a",
        "bracket": "#7dd3fc",
        "text": "#e0f2fe",
        "muted": "#7eb0c4",
        "accent": "#7dd3fc",
        "live": "#7dd3fc",
        "rule": "#14384a",
        "levels": ["#0c1e2c", "#9a3412", "#ea580c", "#fb923c", "#fff7ed"],
        "empty_stroke": "#1c4256",
        "active_stroke": "#ffedd5",
        "beam": "#7dd3fc",
        "ring": "#fdba74",
        "arc": "#155e75",
    },
    "light": {
        "bg_top": "#f7fcfd",
        "bg_bottom": "#d7ebf2",
        "bg_cx": "8%",
        "bg_cy": "55%",
        "frame": "#b5d4e0",
        "bracket": "#0e7490",
        "text": "#082f3a",
        "muted": "#3f6f7d",
        "accent": "#0e7490",
        "live": "#0e7490",
        "rule": "#c5dde6",
        "levels": ["#d3e6ee", "#fdba74", "#f97316", "#c2410c", "#7c2d12"],
        "empty_stroke": "#a9c9d6",
        "active_stroke": "#7c2d12",
        "beam": "#0369a1",
        "ring": "#c2410c",
        "arc": "#9ec4d2",
    },
}

KICKER = "SONAR SWEEP"
BEAM_W = 118.0


def render(calendar: Calendar, theme_name: str, roll: Roll | None = None) -> str:
    stats = calendar.stats()
    theme, roll, mission = prepare(THEMES, "sonar", theme_name, roll, stats)
    geom = geom_for(calendar)
    columns = calendar.columns()
    prefix = f"sonar-{theme_name}"
    svg = Svg()
    add_background(svg, prefix, theme, geom.width, geom.height)
    _defs(svg, prefix, theme, geom)
    if roll.arcs:
        _arcs(svg, prefix, theme, geom)
    _cells(svg, geom, columns, theme, roll.cell_rx)
    _beam(svg, prefix, theme, geom, roll)
    _pings(svg, geom, columns, theme, roll)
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
        f"Deep-space scan for {calendar.login}. {mission.ship}, {mission.stardate}. "
        f"{stats.active_days} contacts, peak {stats.peak_label}."
    )
    return svg.render(geom.width, geom.height, f"{calendar.login} deep scan", desc)


def _defs(svg: Svg, prefix: str, theme: dict, geom) -> None:
    svg.defs(
        f'<linearGradient id="{prefix}-beam" x1="0" y1="0" x2="1" y2="0">'
        f'<stop offset="0" stop-color="{theme["beam"]}" stop-opacity="0"/>'
        f'<stop offset="0.55" stop-color="{theme["beam"]}" stop-opacity="0.04"/>'
        f'<stop offset="0.86" stop-color="{theme["beam"]}" stop-opacity="0.14"/>'
        f'<stop offset="1" stop-color="{theme["accent"]}" stop-opacity="0.38"/>'
        f"</linearGradient>"
    )
    svg.defs(
        f'<clipPath id="{prefix}-clip">'
        f'<rect x="{num(geom.left - 3)}" y="{num(geom.top - 3)}" '
        f'width="{num(geom.grid_right - geom.left + 6)}" height="{num(geom.bottom - geom.top + 6)}"/>'
        f"</clipPath>"
    )


def _arcs(svg: Svg, prefix: str, theme: dict, geom) -> None:
    cx = geom.left - 30
    cy = (geom.top + geom.bottom) / 2
    svg.el(
        f'<g clip-path="url(#{prefix}-clip)" fill="none" stroke="{theme["arc"]}" '
        f'stroke-width="1" opacity="0.55">'
    )
    for radius in (78, 168, 268, 380, 510):
        svg.el(circle(cx, cy, radius))
    svg.el("</g>")


def _cells(svg: Svg, geom, columns, theme: dict, rx: float) -> None:
    for column in columns:
        for day in column:
            if day is None:
                continue
            x, y = geom.origin(day.week, day.weekday)
            level = day.level
            stroke = theme["active_stroke"] if level else theme["empty_stroke"]
            title = ""
            if day.count:
                noun = "contribution" if day.count == 1 else "contributions"
                title = f"<title>{esc(day.date)} · {day.count} {noun}</title>"
            svg.el(
                f"<g>{title}"
                + rect(
                    x,
                    y,
                    geom.cell,
                    geom.cell,
                    fill=theme["levels"][level],
                    stroke=stroke,
                    sw=1.15 if level else 0.7,
                    rx=rx,
                )
                + "</g>"
            )


def beam_travel(geom, roll: Roll) -> tuple[float, float, float]:
    """Return travel start, travel end, and duration. The bright edge is the group origin."""
    start = geom.left - 16
    end = geom.grid_right + roll.beam_w + 12
    if roll.direction < 0:
        start, end = end, start
    return start, end, roll.scale(9.0)


def _beam(svg: Svg, prefix: str, theme: dict, geom, roll: Roll) -> None:
    start, end, dur = beam_travel(geom, roll)
    height = geom.bottom - geom.top
    glow_x = -roll.beam_w if roll.direction > 0 else 0
    svg.el(f'<g clip-path="url(#{prefix}-clip)">')
    svg.el(
        "<g>"
        f'<animateTransform attributeName="transform" type="translate" '
        f'from="{num(start)} {num(geom.top)}" to="{num(end)} {num(geom.top)}" '
        f'dur="{num(dur)}s" repeatCount="indefinite"/>'
        f'<rect x="{num(glow_x)}" y="0" width="{num(roll.beam_w)}" height="{num(height)}" fill="url(#{prefix}-beam)"/>'
        f'<rect x="-0.4" y="0" width="1.5" height="{num(height)}" fill="{theme["accent"]}" opacity="0.9"/>'
        "</g></g>"
    )


def _pings(svg: Svg, geom, columns, theme: dict, roll: Roll) -> None:
    start, end, dur = beam_travel(geom, roll)
    span = end - start
    for column in columns:
        for day in column:
            if day is None or not day.count:
                continue
            cx, cy = geom.center(day.week, day.weekday)
            fraction = (cx - start) / span
            begin = (fraction - 0.18) * dur
            radius = geom.cell * 0.42
            svg.el(
                f'<circle cx="{num(cx)}" cy="{num(cy)}" r="{num(radius)}" fill="none" '
                f'stroke="{theme["ring"]}" stroke-width="1.7" opacity="0">'
                f'<animate attributeName="r" values="{num(radius)};{num(radius)};{num(radius + 13)};{num(radius + 13)}" '
                f'keyTimes="0;0.14;0.36;1" dur="{num(dur)}s" begin="{num(begin)}s" repeatCount="indefinite"/>'
                f'<animate attributeName="opacity" values="0;0;1;0;0" keyTimes="0;0.14;0.22;0.48;1" '
                f'dur="{num(dur)}s" begin="{num(begin)}s" repeatCount="indefinite"/>'
                "</circle>"
            )
            svg.el(
                f'<circle cx="{num(cx)}" cy="{num(cy)}" r="2.3" fill="{theme["ring"]}" opacity="0">'
                f'<animate attributeName="opacity" values="0;0;1;0;0" keyTimes="0;0.15;0.22;0.36;1" '
                f'dur="{num(dur)}s" begin="{num(begin)}s" repeatCount="indefinite"/>'
                "</circle>"
            )
