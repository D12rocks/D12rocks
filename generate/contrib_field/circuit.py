"""Neon backplane. Row buses carry a clock, and a priority trace visits real commit days."""

from __future__ import annotations

from .hud import add_background, draw_chrome
from .layout import geom_for
from .model import Calendar, footer_text, select_nodes
from .roll import Roll, prepare
from .svg import Svg, circle, fade, motion, num, rect

THEMES = {
    "dark": {
        "bg_top": "#142033",
        "bg_bottom": "#07090f",
        "bg_cx": "50%",
        "bg_cy": "0%",
        "frame": "#24344a",
        "bracket": "#5eead4",
        "text": "#e5f4f1",
        "muted": "#89a0b5",
        "accent": "#5eead4",
        "live": "#5eead4",
        "rule": "#1b2c40",
        "levels": ["#161d29", "#134e4a", "#0f766e", "#2dd4bf", "#f0fdfa"],
        "empty_stroke": "#2a3a50",
        "active_stroke": "#99f6e4",
        "bus": "#1d4550",
        "rail": "#245863",
        "route": "#7dfff1",
        "route_glow": "#14b8a6",
        "packet": "#f8fffe",
        "packet_soft": "#5eead4",
        "flare": "#b6fff3",
        "flare_mid": 0.14,
        "flare_tip": 0.72,
        "via": "#071016",
    },
    "light": {
        "bg_top": "#fbfcfe",
        "bg_bottom": "#e4edf5",
        "bg_cx": "50%",
        "bg_cy": "0%",
        "frame": "#c3d2e2",
        "bracket": "#0f766e",
        "text": "#102033",
        "muted": "#5b6e84",
        "accent": "#0f766e",
        "live": "#0f766e",
        "rule": "#d4e0ec",
        "levels": ["#d7e2ee", "#a7e3db", "#2dd4bf", "#0f766e", "#134e4a"],
        "empty_stroke": "#b7c8d8",
        "active_stroke": "#115e59",
        "bus": "#b3c6d6",
        "rail": "#8eabc2",
        "route": "#0f766e",
        "route_glow": "#5eead4",
        "packet": "#042f2e",
        "packet_soft": "#0f766e",
        "flare": "#0f766e",
        "flare_mid": 0.1,
        "flare_tip": 0.38,
        "via": "#f4fbfa",
    },
}

KICKER = "CIRCUIT BUS"


def _path_through(points: list[tuple[float, float]]) -> tuple[str, float]:
    x, y = points[0]
    commands = [f"M {num(x)} {num(y)}"]
    length = 0.0
    for nx, ny in points[1:]:
        if abs(nx - x) > 0.2:
            commands.append(f"H {num(nx)}")
            length += abs(nx - x)
            x = nx
        if abs(ny - y) > 0.2:
            commands.append(f"V {num(ny)}")
            length += abs(ny - y)
            y = ny
    return " ".join(commands), length


def _points(geom, nodes) -> list[tuple[float, float]]:
    first = geom.center(nodes[0].week, nodes[0].weekday)
    last = geom.center(nodes[-1].week, nodes[-1].weekday)
    points = [(geom.left - 1, first[1]), first]
    for node in nodes[1:]:
        points.append(geom.center(node.week, node.weekday))
    points.append((geom.grid_right + 1, last[1]))
    return points


def render(calendar: Calendar, theme_name: str, roll: Roll | None = None) -> str:
    stats = calendar.stats()
    theme, roll, mission = prepare(THEMES, "circuit", theme_name, roll, stats)
    geom = geom_for(calendar)
    columns = calendar.columns()
    prefix = f"circuit-{theme_name}"
    svg = Svg()
    add_background(svg, prefix, theme, geom.width, geom.height)
    _defs(svg, prefix, theme, geom)
    _buses(svg, geom, theme)
    nodes = select_nodes(calendar.days, limit=roll.node_limit)
    route = ""
    length = 0.0
    if nodes:
        route, length = _path_through(_points(geom, nodes))
        _route_style(svg, route, theme)
    _cells(svg, geom, columns, theme, roll.cell_rx)
    _flares(svg, geom, prefix, roll)
    if route:
        _packets(svg, route, roll.scale(max(6.5, length / 130)), theme, roll.packets)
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
        f"Starship reactor core for {calendar.login}. {mission.ship}, {mission.stardate}. "
        f"{stats.total} pulses, {stats.active_days} live cells."
    )
    return svg.render(geom.width, geom.height, f"{calendar.login} reactor core", desc)


def _defs(svg: Svg, prefix: str, theme: dict, geom) -> None:
    svg.defs(
        f'<linearGradient id="{prefix}-flare" x1="0" y1="0" x2="1" y2="0">'
        f'<stop offset="0" stop-color="{theme["flare"]}" stop-opacity="0"/>'
        f'<stop offset="0.5" stop-color="{theme["flare"]}" stop-opacity="{theme["flare_mid"]}"/>'
        f'<stop offset="1" stop-color="{theme["flare"]}" stop-opacity="{theme["flare_tip"]}"/>'
        f"</linearGradient>"
    )
    svg.defs(
        f'<clipPath id="{prefix}-clip">'
        f'<rect x="{num(geom.left - 4)}" y="{num(geom.top - 3)}" '
        f'width="{num(geom.grid_right - geom.left + 8)}" height="{num(geom.bottom - geom.top + 6)}"/>'
        f"</clipPath>"
    )


def _buses(svg: Svg, geom, theme: dict) -> None:
    y0 = geom.row_center(0)
    y1 = geom.row_center(6)
    rail_x = geom.left - 8
    svg.el(
        f'<line x1="{num(rail_x)}" y1="{num(y0)}" x2="{num(rail_x)}" y2="{num(y1)}" '
        f'stroke="{theme["rail"]}" stroke-width="2" stroke-linecap="round"/>'
    )
    for row in range(geom.rows):
        y = geom.row_center(row)
        svg.el(
            f'<line x1="{num(rail_x)}" y1="{num(y)}" x2="{num(geom.grid_right)}" y2="{num(y)}" '
            f'stroke="{theme["bus"]}" stroke-width="1.3" stroke-linecap="round"/>'
        )
        svg.el(rect(rail_x - 2.3, y - 2.3, 4.6, 4.6, fill=theme["rail"], rx=0.8))


def _route_style(svg: Svg, path: str, theme: dict) -> None:
    svg.el(
        f'<path d="{path}" fill="none" stroke="{theme["route_glow"]}" stroke-width="5.5" '
        f'stroke-linejoin="round" stroke-linecap="round" opacity="0.34"/>'
    )
    svg.el(
        f'<path d="{path}" fill="none" stroke="{theme["route"]}" stroke-width="1.5" '
        f'stroke-linejoin="round" stroke-linecap="round"/>'
    )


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
                title = f"<title>{day.date} · {day.count} {noun}</title>"
            svg.el(
                f"<g>{title}"
                + rect(
                    x,
                    y,
                    geom.cell,
                    geom.cell,
                    fill=theme["levels"][level],
                    stroke=stroke,
                    sw=1.15 if level else 0.75,
                    rx=rx,
                )
                + "</g>"
            )
            if day.count:
                cx, cy = geom.center(day.week, day.weekday)
                svg.el(circle(cx, cy, 2.55, fill="none", stroke=theme["active_stroke"], sw=0.7))
                svg.el(circle(cx, cy, 1.45, fill=theme["via"]))


def _flares(svg: Svg, geom, prefix: str, roll: Roll) -> None:
    dur = roll.scale(7.4)
    flare_w = 42
    half = flare_w / 2
    travel_from = geom.left - 8 - half
    travel_to = geom.grid_right + 8 + half
    if roll.direction < 0:
        travel_from, travel_to = travel_to, travel_from
    svg.el(f'<g clip-path="url(#{prefix}-clip)">')
    for row in range(geom.rows):
        y = geom.row_center(row)
        begin = -(row * 0.42)
        svg.el(
            "<g>"
            f'<animateTransform attributeName="transform" type="translate" '
            f'from="{num(travel_from)} {num(y)}" to="{num(travel_to)} {num(y)}" '
            f'dur="{num(dur)}s" begin="{num(begin)}s" repeatCount="indefinite"/>'
            f'<rect x="{num(-half)}" y="{num(-(geom.cell / 2 + 1))}" width="{num(flare_w)}" '
            f'height="{num(geom.cell + 2)}" rx="{num(geom.cell / 2)}" fill="url(#{prefix}-flare)"/>'
            "</g>"
        )
    svg.el("</g>")


def _packets(svg: Svg, path: str, dur: float, theme: dict, packets: int) -> None:
    for index in range(packets):
        base = -(index * dur / packets)
        layers = (
            (0.22, 5.4, theme["packet_soft"], "0;0.22;0.22;0", "0;0.12;0.78;1"),
            (0.1, 3.3, theme["packet_soft"], "0;0.7;0.7;0", "0;0.1;0.8;1"),
            (0.0, 2.15, theme["packet"], "0;1;1;0", "0;0.08;0.84;1"),
        )
        for delay, radius, color, values, keys in layers:
            svg.el(
                f'<circle r="{num(radius)}" fill="{color}" opacity="0">'
                f"{motion(path, dur, base + delay)}"
                f"{fade(dur, base + delay, values, keys)}"
            "</circle>"
        )
