"""A looping terminal boot that types the year's real contribution stats, then compiles the grid."""

from __future__ import annotations

from .hud import add_background, brackets
from .layout import WIDTH
from .model import Calendar, footer_text, month_markers
from .roll import Mission, Roll, prepare
from .svg import FONT, Svg, esc, num, rect, text

HEIGHT = 304
DUR = 12.0
FADE_START = 10.7
FADE_END = 11.35

THEMES = {
    "dark": {
        "bg_top": "#101a14",
        "bg_bottom": "#070a08",
        "bg_cx": "50%",
        "bg_cy": "0%",
        "frame": "#1d3a2a",
        "bracket": "#d6ff4a",
        "text": "#e7ffef",
        "muted": "#8fad98",
        "accent": "#d6ff4a",
        "live": "#d6ff4a",
        "rule": "#1d3a2a",
        "levels": ["#121c16", "#166534", "#4ade80", "#bbf7d0", "#f7fee7"],
        "empty_stroke": "#1f3d2c",
        "active_stroke": "#ecfccb",
        "track": "#15241b",
        "scan": "#e7ffef",
        "glitch": "#ff4d8d",
    },
    "light": {
        "bg_top": "#fbfcf8",
        "bg_bottom": "#e6efe4",
        "bg_cx": "50%",
        "bg_cy": "0%",
        "frame": "#c9dbc8",
        "bracket": "#3f6212",
        "text": "#142117",
        "muted": "#4d6b56",
        "accent": "#4d7c0f",
        "live": "#4d7c0f",
        "rule": "#d5e4d4",
        "levels": ["#e5eee4", "#86efac", "#22c55e", "#166534", "#052e16"],
        "empty_stroke": "#c5d8c6",
        "active_stroke": "#14532d",
        "track": "#d5e4d4",
        "scan": "#142117",
        "glitch": "#be185d",
    },
}


def render(calendar: Calendar, theme_name: str, roll: Roll | None = None) -> str:
    stats = calendar.stats()
    theme, roll, mission = prepare(THEMES, "terminal", theme_name, roll, stats)
    loop = roll.scale(DUR)
    columns = calendar.columns()
    prefix = f"tty-{theme_name}"
    svg = Svg()
    add_background(svg, prefix, theme, WIDTH, HEIGHT)
    _scanlines(svg, prefix, theme, loop)
    brackets(svg, WIDTH, HEIGHT, theme["bracket"])
    svg.el(
        f'<rect x="20" y="96" width="{WIDTH - 40}" height="2" fill="{theme["glitch"]}" opacity="0">'
        f'<animate attributeName="opacity" values="0;0;0.7;0;0" keyTimes="0;0.88;0.9;0.93;1" '
        f'dur="{num(loop)}s" repeatCount="indefinite"/>'
        f"</rect>"
    )
    _title(svg, theme, mission)
    lines = _lines(calendar, theme, mission, roll.voice)
    for index, segments in enumerate(lines):
        _line(svg, 28, 56 + index * 16, segments, 0.2 + index * 0.42, theme, glitch=(index in (0, 3)), loop=loop)
    _cursor(svg, lines[0], theme, loop)
    _progress(svg, theme, loop)
    _grid(svg, calendar, columns, theme, loop)
    svg.el(text(28, 292, footer_text(stats), fill=theme["muted"], size=9, spacing=0.6))
    desc = (
        f"Ship AI boot for {calendar.login}. {mission.ship}, {mission.stardate}. "
        f"{stats.total} log entries, peak {stats.peak_label}."
    )
    return svg.render(WIDTH, HEIGHT, f"{calendar.login} ship AI", desc)


def _scanlines(svg: Svg, prefix: str, theme: dict, loop: float) -> None:
    svg.defs(
        f'<pattern id="{prefix}-scan" width="3" height="3" patternUnits="userSpaceOnUse">'
        f'<rect width="3" height="1" fill="{theme["scan"]}" opacity="0.045"/>'
        f"</pattern>"
    )
    svg.el(rect(9, 9, WIDTH - 18, HEIGHT - 18, fill=f"url(#{prefix}-scan)"))
    svg.el(
        f'<rect x="12" width="{WIDTH - 24}" height="14" fill="{theme["scan"]}" opacity="0.035">'
        f'<animate attributeName="y" from="14" to="{HEIGHT - 20}" dur="{num(loop * 5.5 / DUR)}s" repeatCount="indefinite"/>'
        f"</rect>"
    )


def _title(svg: Svg, theme: dict, mission: Mission) -> None:
    svg.el(
        f'<circle cx="28" cy="26" r="3.1" fill="{theme["live"]}">'
        f'<animate attributeName="opacity" values="1;0.2;1" dur="2.2s" repeatCount="indefinite"/>'
        f"</circle>"
    )
    svg.el(text(40, 26, f"{mission.ai}  ·  {mission.ship}", fill=theme["text"], size=12, spacing=0.8, weight=650))
    svg.el(text(WIDTH - 28, 26, mission.stardate, fill=theme["muted"], size=10, anchor="end", spacing=1.1))
    svg.el(f'<line x1="22" y1="40" x2="{WIDTH - 22}" y2="40" stroke="{theme["rule"]}" stroke-width="1"/>')


def _lines(calendar: Calendar, theme: dict, mission: Mission, voice: int) -> list[list[tuple[str, str]]]:
    stats = calendar.stats()
    quiet = max(len(calendar.days) - stats.active_days, 0)
    peak = "none"
    if stats.peak_date and stats.peak_count:
        peak = f"{stats.peak_count}  {stats.peak_date}"
    accent = theme["accent"]
    text_color = theme["text"]
    muted = theme["muted"]
    prompts = ("./wake --lattice", "./trace --sector", "./hail --deep")
    mounts = ("mount core", "open blackbox", "sync lattice")
    readies = (mission.status.lower(), "locked", "open")
    return [
        [
            (f"{mission.ai.lower()}@{mission.ship_name.lower()}", accent),
            (":~$ ", muted),
            (prompts[voice], text_color),
        ],
        [(mission.stardate + "  ", text_color), (mission.sector.lower(), muted)],
        [(mounts[voice] + " ", text_color), ("............ ", muted), (readies[voice], accent)],
        [
            (f"commits {stats.total}", text_color),
            ("    ", muted),
            (f"active {stats.active_days}", text_color),
            ("    ", muted),
            (f"quiet {quiet}", muted),
        ],
        [("peak ", muted), (peak, text_color)],
        [
            ("streak now ", muted),
            (str(stats.current_streak), accent if stats.current_streak else text_color),
            ("    best ", muted),
            (str(stats.longest_streak), text_color),
        ],
    ]


def _opacity_anim(t_in: float, loop: float) -> str:
    a = t_in / DUR
    b = min(a + 0.012, FADE_START / DUR - 0.02)
    c = FADE_START / DUR
    d = FADE_END / DUR
    return (
        f'<animate attributeName="opacity" values="0;0;1;1;0;0" '
        f'keyTimes="0;{a:.4f};{b:.4f};{c:.4f};{d:.4f};1" '
        f'dur="{num(loop)}s" repeatCount="indefinite"/>'
    )


def _line(
    svg: Svg,
    x: float,
    y: float,
    segments: list[tuple[str, str]],
    t_in: float,
    theme: dict,
    glitch: bool,
    loop: float,
) -> None:
    svg.el(f"<g>{_opacity_anim(t_in, loop)}{_rich_text(x, y, segments)}</g>")
    if not glitch:
        return
    shifted = [(content, theme["glitch"]) for content, _color in segments]
    svg.el(
        f'<g opacity="0">{_glitch_anim(loop)}'
        f'<g transform="translate(2.5 0)">{_rich_text(x, y, shifted)}</g>'
        f"</g>"
    )


def _rich_text(x: float, y: float, segments: list[tuple[str, str]]) -> str:
    tspans = []
    for index, (content, color) in enumerate(segments):
        extra = f' x="{num(x)}"' if index == 0 else ""
        tspans.append(f'<tspan fill="{color}"{extra}>{esc(content)}</tspan>')
    return (
        f'<text y="{num(y)}" font-family="{FONT}" font-size="13" dominant-baseline="middle">'
        + "".join(tspans)
        + "</text>"
    )


def _glitch_anim(loop: float) -> str:
    return (
        f'<animate attributeName="opacity" values="0;0;0.9;0;0.75;0;0" '
        f'keyTimes="0;0.875;0.892;0.91;0.93;0.948;1" dur="{num(loop)}s" repeatCount="indefinite"/>'
    )


def _cursor(svg: Svg, segments: list[tuple[str, str]], theme: dict, loop: float) -> None:
    written = "".join(content for content, _color in segments)
    # 13px monospace on this system is ~7.8px per glyph. Tuned against the preview.
    x = 28 + len(written) * 7.8 + 4
    svg.el(
        f'<g>{_opacity_anim(0.2, loop)}'
        f'<rect x="{num(x)}" y="50" width="8" height="12" fill="{theme["accent"]}">'
        f'<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;0.48;0.5;1" '
        f'dur="1.05s" repeatCount="indefinite"/>'
        f"</rect></g>"
    )


def _progress(svg: Svg, theme: dict, loop: float) -> None:
    y = 156
    width = 240
    svg.el(f"<g>{_opacity_anim(2.3, loop)}{rect(28, y, width, 5, fill=theme['track'], rx=2.5)}</g>")
    a, b, c, d = 2.35 / DUR, 4.15 / DUR, FADE_START / DUR, FADE_END / DUR
    svg.el(
        f'<rect x="28" y="{y}" width="0" height="5" rx="2.5" fill="{theme["accent"]}">'
        f'<animate attributeName="width" values="0;0;{width};{width};0;0" '
        f'keyTimes="0;{a:.4f};{b:.4f};{c:.4f};{d:.4f};1" dur="{num(loop)}s" repeatCount="indefinite"/>'
        f"</rect>"
    )


def _grid(svg: Svg, calendar: Calendar, columns, theme: dict, loop: float) -> None:
    cols = max(len(columns), 1)
    left = 28
    right = WIDTH - 22
    top = 186
    bottom = 276
    step_x = (right - left) / cols
    step_y = (bottom - top) / 7
    cell = min(step_x - 2.4, step_y - 2.6, 12)
    for index, label in month_markers(columns):
        x = left + index * step_x
        if x > WIDTH - 52:
            continue
        svg.el(
            f"<g>{_opacity_anim(3.15, loop)}"
            + text(x, 178, label, fill=theme["muted"], size=8, spacing=0.6)
            + "</g>"
        )
    for week, column in enumerate(columns):
        t_in = 3.3 + (week / max(cols - 1, 1)) * 1.5
        for weekday, day in enumerate(column):
            if day is None:
                continue
            inset_x = (step_x - cell) / 2
            inset_y = (step_y - cell) / 2
            x = left + week * step_x + inset_x
            y = top + weekday * step_y + inset_y
            level = day.level
            stroke = theme["active_stroke"] if level else theme["empty_stroke"]
            title = ""
            if day.count:
                noun = "contribution" if day.count == 1 else "contributions"
                title = f"<title>{esc(day.date)} · {day.count} {noun}</title>"
            svg.el(
                f"<g>{_opacity_anim(t_in, loop)}{title}"
                + rect(
                    x,
                    y,
                    cell,
                    cell,
                    fill=theme["levels"][level],
                    stroke=stroke,
                    sw=0.8 if level else 0.5,
                    rx=1.8,
                )
                + "</g>"
            )

