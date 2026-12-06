"""Shared panel chrome so the set reads as one instrument."""

from __future__ import annotations

from .layout import FOOTER_Y, MISSION_Y, MONTH_Y, RULE_Y, TITLE_Y, Geom
from .model import Stats, month_markers
from .roll import Mission
from .svg import Svg, num, rect, text


def add_background(svg: Svg, prefix: str, theme: dict, width: int, height: int) -> None:
    svg.defs(
        f'<radialGradient id="{prefix}-bg" cx="{theme.get("bg_cx", "50%")}" '
        f'cy="{theme.get("bg_cy", "18%")}" r="95%">'
        f'<stop offset="0%" stop-color="{theme["bg_top"]}"/>'
        f'<stop offset="100%" stop-color="{theme["bg_bottom"]}"/>'
        f"</radialGradient>"
    )
    svg.el(rect(0, 0, width, height, fill=f"url(#{prefix}-bg)"))
    svg.el(
        rect(
            8.5,
            8.5,
            width - 17,
            height - 17,
            fill="none",
            stroke=theme["frame"],
            sw=1,
            rx=12,
        )
    )


def brackets(svg: Svg, width: int, height: int, color: str) -> None:
    arm = 11
    inset = 16
    corners = (
        (inset, inset, 1, 1),
        (width - inset, inset, -1, 1),
        (inset, height - inset, 1, -1),
        (width - inset, height - inset, -1, -1),
    )
    for x, y, sx, sy in corners:
        svg.el(
            f'<path d="M {num(x)} {num(y + sy * arm)} V {num(y)} H {num(x + sx * arm)}" '
            f'fill="none" stroke="{color}" stroke-width="1.25" stroke-linecap="square"/>'
        )


def draw_chrome(
    svg: Svg,
    theme: dict,
    geom: Geom,
    *,
    login: str,
    kicker: str,
    stats: Stats,
    columns,
    footer: str,
    legend: bool = True,
    show_days: bool = True,
    mission: Mission | None = None,
) -> None:
    brackets(svg, geom.width, geom.height, theme["bracket"])

    pip_x = 28
    svg.el(
        f'<circle cx="{pip_x}" cy="{TITLE_Y}" r="3.1" fill="{theme["live"]}">'
        f'<animate attributeName="opacity" values="1;0.2;1" dur="2.2s" repeatCount="indefinite"/>'
        f"</circle>"
    )
    svg.el(
        text(
            pip_x + 10,
            TITLE_Y,
            login.upper(),
            fill=theme["text"],
            size=12,
            spacing=1.6,
            weight=650,
        )
    )
    span_x = max(176, 40 + len(login) * 10)
    identity = f"{mission.ship}  ·  {mission.stardate}" if mission else stats.span_label
    svg.el(
        text(
            span_x,
            TITLE_Y,
            identity,
            fill=theme["muted"],
            size=10,
            spacing=1.1,
        )
    )
    svg.el(
        text(
            geom.width - 28,
            TITLE_Y,
            kicker,
            fill=theme["accent"],
            size=11,
            anchor="end",
            spacing=1.8,
            weight=650,
        )
    )
    if mission:
        svg.el(
            text(
                28,
                MISSION_Y,
                mission.banner,
                fill=theme["muted"],
                size=9,
                spacing=0.4,
            )
        )
        svg.el(
            text(
                geom.width - 28,
                MISSION_Y,
                mission.status,
                fill=theme["accent"],
                size=9,
                anchor="end",
                spacing=1.4,
                weight=650,
            )
        )
    svg.el(
        f'<line x1="22" y1="{RULE_Y}" x2="{geom.width - 22}" y2="{RULE_Y}" '
        f'stroke="{theme["rule"]}" stroke-width="1"/>'
    )

    for index, label in month_markers(columns):
        x = geom.center(index, 0)[0]
        if x > geom.width - 46:
            continue
        svg.el(text(x, MONTH_Y, label, fill=theme["muted"], size=9, spacing=0.8))

    if show_days:
        for weekday, label in ((1, "MON"), (3, "WED"), (5, "FRI")):
            y = geom.row_center(weekday)
            svg.el(
                text(
                    geom.left - 12,
                    y,
                    label,
                    fill=theme["muted"],
                    size=8,
                    anchor="end",
                    spacing=0.6,
                )
            )

    svg.el(
        text(
            28,
            FOOTER_Y,
            footer,
            fill=theme["muted"],
            size=9,
            spacing=0.7,
        )
    )
    if legend:
        _legend(svg, theme, geom)


def _legend(svg: Svg, theme: dict, geom: Geom) -> None:
    colors = theme["levels"]
    box = 8
    gap = 3
    total = len(colors) * box + (len(colors) - 1) * gap
    x = geom.width - 28 - total
    y = FOOTER_Y - box / 2
    for index, color in enumerate(colors):
        svg.el(rect(x + index * (box + gap), y, box, box, fill=color, rx=1.5))
