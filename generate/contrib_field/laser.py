"""A tracking laser. The reticle slews to each real commit and holds a lock."""

from __future__ import annotations

from .hud import add_background, draw_chrome
from .layout import geom_for
from .model import Calendar, Day, footer_text
from .roll import Roll, prepare
from .svg import Svg, esc, num, rect

THEMES = {
    "dark": {
        "bg_top": "#2a1014",
        "bg_bottom": "#100608",
        "bg_cx": "18%",
        "bg_cy": "40%",
        "frame": "#4a2430",
        "bracket": "#ff5a6a",
        "text": "#ffe4e8",
        "muted": "#c48b96",
        "accent": "#ff4d5a",
        "live": "#ff4d5a",
        "rule": "#3a1c24",
        "levels": ["#1a1014", "#7f1d1d", "#e11d48", "#fb7185", "#fff1f2"],
        "empty_stroke": "#3a242c",
        "active_stroke": "#ffe4e6",
        "beam": "#ff2d3a",
        "beam_hot": "#ffe4e6",
        "reticle": "#ff8b96",
    },
    "light": {
        "bg_top": "#fffafa",
        "bg_bottom": "#f8e8ea",
        "bg_cx": "18%",
        "bg_cy": "30%",
        "frame": "#ecc6cc",
        "bracket": "#be123c",
        "text": "#3f0d18",
        "muted": "#8a5360",
        "accent": "#be123c",
        "live": "#e11d48",
        "rule": "#f3d0d6",
        "levels": ["#f3e4e7", "#fecdd3", "#fb7185", "#be123c", "#4c0519"],
        "empty_stroke": "#e4c4cb",
        "active_stroke": "#881337",
        "beam": "#e11d48",
        "beam_hot": "#9f1239",
        "reticle": "#be123c",
    },
}

KICKER = "LASER LOCK"
DUR = 12.0


def render(calendar: Calendar, theme_name: str, roll: Roll | None = None) -> str:
    global DUR
    stats = calendar.stats()
    theme, roll, mission = prepare(THEMES, "laser", theme_name, roll, stats)
    DUR = roll.scale(12.0)
    geom = geom_for(calendar)
    columns = calendar.columns()
    targets = sorted((day for day in calendar.days if day.count > 0), key=lambda day: day.date)
    prefix = f"laser-{theme_name}"
    svg = Svg()
    add_background(svg, prefix, theme, geom.width, geom.height)
    _cells(svg, geom, columns, theme, roll.cell_rx)
    _turret(svg, geom, theme)
    if targets:
        _beam(svg, geom, targets, theme)
        _reticle(svg, geom, targets, theme)
        _impacts(svg, geom, targets, theme)
    else:
        _idle(svg, geom, theme)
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
        f"Orbital defence grid for {calendar.login}. {mission.ship}, {mission.stardate}. "
        f"The reticle acquires {len(targets)} targets."
    )
    return svg.render(geom.width, geom.height, f"{calendar.login} defence grid", desc)


def _cells(svg: Svg, geom, columns, theme: dict, rx: float) -> None:
    for column in columns:
        for day in column:
            if day is None:
                continue
            x, y = geom.origin(day.week, day.weekday)
            level = day.level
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
                    stroke=theme["active_stroke"] if level else theme["empty_stroke"],
                    sw=1.15 if level else 0.7,
                    rx=rx,
                )
                + "</g>"
            )


def _turret(svg: Svg, geom, theme: dict) -> None:
    x, y = _emitter(geom)
    svg.el(
        f'<path d="M {num(x)} {num(y - 7)} L {num(x + 6)} {num(y)} L {num(x)} {num(y + 7)} L {num(x - 6)} {num(y)} Z" '
        f'fill="{theme["beam"]}"/>'
    )
    svg.el(
        f'<circle cx="{num(x)}" cy="{num(y)}" r="2.1" fill="{theme["beam_hot"]}">'
        f'<animate attributeName="opacity" values="1;0.35;1" dur="0.8s" repeatCount="indefinite"/>'
        f"</circle>"
    )


def _emitter(geom) -> tuple[float, float]:
    return geom.left - 2, (geom.top + geom.bottom) / 2


def _track(geom, targets: list[Day]) -> tuple[str, str, str, str, str]:
    """Translate values, x values, y values, keyTimes, keySplines for one lock cycle."""
    points = [geom.center(day.week, day.weekday) for day in targets]
    n = len(points)
    raw_times: list[float] = []
    xs: list[float] = []
    ys: list[float] = []
    for index, (x, y) in enumerate(points):
        raw_times.append(index / n)
        xs.append(x)
        ys.append(y)
        raw_times.append((index + 0.7) / n if index < n - 1 else 1.0)
        xs.append(x)
        ys.append(y)
    times = _monotone(raw_times)
    key_times = ";".join(f"{t:.4f}" for t in times)
    splines = ";".join(["0.45 0 0.15 1"] * (len(times) - 1))
    translate = ";".join(f"{num(x)} {num(y)}" for x, y in zip(xs, ys))
    return translate, ";".join(num(x) for x in xs), ";".join(num(y) for y in ys), key_times, splines


def _monotone(times: list[float]) -> list[float]:
    out: list[float] = []
    previous = -1.0
    for value in times:
        value = min(1.0, max(0.0, value))
        if value <= previous:
            value = min(1.0, previous + 0.004)
        out.append(value)
        previous = value
    out[0] = 0.0
    out[-1] = 1.0
    if len(out) > 2 and out[-1] <= out[-2]:
        out[-2] = 0.992
    return out


def _beam(svg: Svg, geom, targets: list[Day], theme: dict) -> None:
    ex, ey = _emitter(geom)
    _translate, xs, ys, key_times, splines = _track(geom, targets)
    svg.el(
        f'<line x1="{num(ex)}" y1="{num(ey)}" x2="{num(ex)}" y2="{num(ey)}" '
        f'stroke="{theme["beam"]}" stroke-width="5" stroke-linecap="round" opacity="0.28">'
        f'<animate attributeName="x2" values="{xs}" keyTimes="{key_times}" calcMode="spline" '
        f'keySplines="{splines}" dur="{num(DUR)}s" repeatCount="indefinite"/>'
        f'<animate attributeName="y2" values="{ys}" keyTimes="{key_times}" calcMode="spline" '
        f'keySplines="{splines}" dur="{num(DUR)}s" repeatCount="indefinite"/>'
        f"</line>"
    )
    svg.el(
        f'<line x1="{num(ex)}" y1="{num(ey)}" x2="{num(ex)}" y2="{num(ey)}" '
        f'stroke="{theme["beam_hot"]}" stroke-width="1.4" stroke-linecap="round">'
        f'<animate attributeName="x2" values="{xs}" keyTimes="{key_times}" calcMode="spline" '
        f'keySplines="{splines}" dur="{num(DUR)}s" repeatCount="indefinite"/>'
        f'<animate attributeName="y2" values="{ys}" keyTimes="{key_times}" calcMode="spline" '
        f'keySplines="{splines}" dur="{num(DUR)}s" repeatCount="indefinite"/>'
        f"</line>"
    )


def _reticle(svg: Svg, geom, targets: list[Day], theme: dict) -> None:
    translate, _xs, _ys, key_times, splines = _track(geom, targets)
    arm = 9
    gap = 3.2
    color = theme["reticle"]
    svg.el("<g>")
    svg.el(
        f'<animateTransform attributeName="transform" type="translate" values="{translate}" '
        f'keyTimes="{key_times}" calcMode="spline" keySplines="{splines}" '
        f'dur="{num(DUR)}s" repeatCount="indefinite"/>'
    )
    for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        x0 = sx * gap
        y0 = sy * gap
        svg.el(
            f'<path d="M {num(x0)} {num(sy * arm)} V {num(y0)} H {num(sx * arm)}" '
            f'fill="none" stroke="{color}" stroke-width="1.3"/>'
        )
    svg.el(f'<circle r="1.5" fill="{theme["beam_hot"]}"/>')
    svg.el("</g>")


def _impacts(svg: Svg, geom, targets: list[Day], theme: dict) -> None:
    n = len(targets)
    for index, day in enumerate(targets):
        cx, cy = geom.center(day.week, day.weekday)
        peak = min(0.9, max(0.06, (index + 0.35) / n))
        start = max(0.015, peak - 0.04)
        end = min(0.97, peak + 0.06)
        if not (start < peak < end):
            continue
        svg.el(
            f'<circle cx="{num(cx)}" cy="{num(cy)}" r="{num(geom.cell * 0.7)}" fill="none" '
            f'stroke="{theme["beam"]}" stroke-width="1.4" opacity="0">'
            f'<animate attributeName="r" values="{num(geom.cell * 0.4)};{num(geom.cell * 0.4)};{num(geom.cell)};{num(geom.cell)}" '
            f'keyTimes="0;{start:.4f};{end:.4f};1" dur="{num(DUR)}s" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="0;0;1;0;0" '
            f'keyTimes="0;{start:.4f};{peak:.4f};{end:.4f};1" dur="{num(DUR)}s" repeatCount="indefinite"/>'
            f"</circle>"
        )


def _idle(svg: Svg, geom, theme: dict) -> None:
    y = geom.row_center(3)
    svg.el(
        "<g>"
        f'<animateTransform attributeName="transform" type="translate" '
        f'from="{num(geom.left)} {num(y)}" to="{num(geom.grid_right)} {num(y)}" '
        f'dur="8s" repeatCount="indefinite"/>'
        f'<circle r="4" fill="none" stroke="{theme["reticle"]}" stroke-width="1.2"/>'
        "</g>"
    )
