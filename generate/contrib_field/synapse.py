"""Commit days as neurons. Axons follow the year, and spikes travel the real signal path."""

from __future__ import annotations

import math

from .hud import add_background, draw_chrome
from .layout import geom_for
from .model import Calendar, Day, footer_text, select_nodes
from .roll import Roll, prepare
from .svg import Svg, circle, esc, fade, motion, num

THEMES = {
    "dark": {
        "bg_top": "#24143a",
        "bg_bottom": "#09060f",
        "bg_cx": "70%",
        "bg_cy": "20%",
        "frame": "#342252",
        "bracket": "#f0abfc",
        "text": "#fae8ff",
        "muted": "#c4b5d0",
        "accent": "#e879f9",
        "live": "#e879f9",
        "rule": "#2c1d42",
        "levels": ["#1b1328", "#7e22ce", "#d946ef", "#f5d0fe", "#fdf4ff"],
        "dot": "#3a2a52",
        "mesh": "#2a1b3e",
        "edge": "#e879f9",
        "edge_glow": "#a21caf",
        "signal": "#f8fafc",
        "signal_soft": "#67e8f9",
    },
    "light": {
        "bg_top": "#fdfbff",
        "bg_bottom": "#efe6f6",
        "bg_cx": "70%",
        "bg_cy": "0%",
        "frame": "#ddcfe8",
        "bracket": "#a21caf",
        "text": "#2e1064",
        "muted": "#6d5484",
        "accent": "#a21caf",
        "live": "#a21caf",
        "rule": "#e6d9ef",
        "levels": ["#efe6f6", "#e9d5ff", "#c026d3", "#86198f", "#4a044e"],
        "dot": "#d9cbe4",
        "mesh": "#e4d7ee",
        "edge": "#a21caf",
        "edge_glow": "#f0abfc",
        "signal": "#3b0764",
        "signal_soft": "#0369a1",
    },
}

KICKER = "SYNAPSE MAP"


def render(calendar: Calendar, theme_name: str, roll: Roll | None = None) -> str:
    stats = calendar.stats()
    theme, roll, mission = prepare(THEMES, "synapse", theme_name, roll, stats)
    geom = geom_for(calendar)
    columns = calendar.columns()
    nodes = select_nodes(calendar.days, limit=roll.node_limit)
    node_dates = {day.date for day in nodes}
    svg = Svg()
    add_background(svg, f"synapse-{theme_name}", theme, geom.width, geom.height)
    _mesh(svg, geom, theme)
    edges = _edges(geom, nodes, roll.bend)
    _draw_edges(svg, edges, theme)
    _dots(svg, geom, columns, theme, node_dates)
    _neurons(svg, geom, nodes, theme)
    _spikes(svg, edges, theme, roll)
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
        f"Hive mind of {calendar.login}. {mission.ship}, {mission.stardate}. "
        f"{stats.total} spikes across {stats.active_days} neurons."
    )
    return svg.render(geom.width, geom.height, f"{calendar.login} hive mind", desc)


def _mesh(svg: Svg, geom, theme: dict) -> None:
    for row in range(geom.rows):
        y = geom.row_center(row)
        svg.el(
            f'<line x1="{num(geom.left)}" y1="{num(y)}" x2="{num(geom.grid_right)}" y2="{num(y)}" '
            f'stroke="{theme["mesh"]}" stroke-width="1"/>'
        )


def _curve(p1: tuple[float, float], p2: tuple[float, float], bend: float) -> tuple[str, float]:
    x1, y1 = p1
    x2, y2 = p2
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy) or 1.0
    bend = math.copysign(min(abs(bend), length * 0.38), bend)
    ox, oy = -dy / length, dx / length
    cx, cy = (x1 + x2) / 2 + ox * bend, (y1 + y2) / 2 + oy * bend
    path = f"M {num(x1)} {num(y1)} Q {num(cx)} {num(cy)} {num(x2)} {num(y2)}"
    return path, length


def _edges(geom, nodes: list[Day], bend: float) -> list[tuple[str, float]]:
    if not nodes:
        y = geom.row_center(3)
        path = f"M {num(geom.left)} {num(y)} L {num(geom.grid_right)} {num(y)}"
        return [(path, geom.grid_right - geom.left)]
    points = [geom.center(day.week, day.weekday) for day in nodes]
    points.insert(0, (geom.left, points[0][1]))
    points.append((geom.grid_right, points[-1][1]))
    edges = []
    for index in range(len(points) - 1):
        signed = bend if index % 2 == 0 else -bend
        edges.append(_curve(points[index], points[index + 1], signed))
    return edges


def _draw_edges(svg: Svg, edges: list[tuple[str, float]], theme: dict) -> None:
    for path, _length in edges:
        svg.el(
            f'<path d="{path}" fill="none" stroke="{theme["edge_glow"]}" stroke-width="4.5" '
            f'stroke-linecap="round" opacity="0.22"/>'
        )
        svg.el(
            f'<path d="{path}" fill="none" stroke="{theme["edge"]}" stroke-width="1.25" '
            f'stroke-linecap="round" opacity="0.9"/>'
        )


def _dots(svg: Svg, geom, columns, theme: dict, node_dates: set[str]) -> None:
    for column in columns:
        for day in column:
            if day is None or day.date in node_dates:
                continue
            cx, cy = geom.center(day.week, day.weekday)
            if day.count:
                svg.el(circle(cx, cy, 2.5, fill=theme["levels"][max(day.level, 1)]))
            else:
                svg.el(circle(cx, cy, 1.35, fill=theme["dot"]))


def _neurons(svg: Svg, geom, nodes: list[Day], theme: dict) -> None:
    if not nodes:
        return
    peak = max(day.count for day in nodes) or 1
    for index, day in enumerate(nodes):
        cx, cy = geom.center(day.week, day.weekday)
        radius = 3.8 + 7.2 * math.sqrt(day.count / peak)
        color = theme["levels"][max(day.level, 1)]
        noun = "contribution" if day.count == 1 else "contributions"
        phase = index * 0.37
        svg.el(f"<g><title>{esc(day.date)} · {day.count} {noun}</title>")
        svg.el(circle(cx, cy, radius + 7, fill=color, opacity=0.16))
        svg.el(circle(cx, cy, radius, fill=color))
        svg.el(circle(cx, cy, max(1.6, radius * 0.38), fill=theme["signal"], opacity=0.92))
        svg.el(
            f'<circle cx="{num(cx)}" cy="{num(cy)}" r="{num(radius)}" fill="none" '
            f'stroke="{color}" stroke-width="1" opacity="0">'
            f'<animate attributeName="r" values="{num(radius)};{num(radius + 13)}" '
            f'dur="2.8s" begin="{num(phase)}s" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="0.7;0" dur="2.8s" begin="{num(phase)}s" '
            f'repeatCount="indefinite"/>'
            f"</circle></g>"
        )


def _spikes(svg: Svg, edges: list[tuple[str, float]], theme: dict, roll: Roll) -> None:
    for path, length in edges:
        dur = roll.scale(max(1.7, length / 95))
        for slot, radius, color, values in (
            (0.0, 2.15, theme["signal"], "0;1;1;0"),
            (dur * 0.5, 3.4, theme["signal_soft"], "0;0.45;0.45;0"),
        ):
            svg.el(
                f'<circle r="{num(radius)}" fill="{color}" opacity="0">'
                f"{motion(path, dur, -slot)}"
                f'{fade(dur, -slot, values, "0;0.12;0.78;1")}'
                "</circle>"
            )
