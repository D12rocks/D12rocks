"""Small SVG writer. Animations are SMIL so they run inside <img> on GitHub."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

SVG_NS = "http://www.w3.org/2000/svg"
XLINK_NS = "http://www.w3.org/1999/xlink"
FONT = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"


def num(value: float) -> str:
    value = float(value)
    if abs(value - round(value)) < 1e-6:
        return str(int(round(value)))
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    if text == "-0":
        return "0"
    return text


def esc(value: object) -> str:
    return escape(str(value), {'"': "&quot;", "'": "&apos;"})


class Svg:
    def __init__(self) -> None:
        self._defs: list[str] = []
        self._body: list[str] = []

    def defs(self, element: str) -> None:
        self._defs.append(element.strip())

    def el(self, element: str) -> None:
        self._body.append(element.strip())

    def render(self, width: int, height: int, title: str, desc: str) -> str:
        defs = "\n".join(self._defs)
        body = "\n".join(self._body)
        return (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="{SVG_NS}" xmlns:xlink="{XLINK_NS}" '
            f'width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
            f'role="img" shape-rendering="geometricPrecision">\n'
            f"<title>{esc(title)}</title>\n"
            f"<desc>{esc(desc)}</desc>\n"
            f"<defs>\n{defs}\n</defs>\n"
            f"{body}\n"
            "</svg>\n"
        )


def rect(
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    fill: str | None = None,
    stroke: str | None = None,
    sw: float | None = None,
    rx: float | None = None,
    opacity: float | None = None,
    extra: str = "",
) -> str:
    parts = [
        f'<rect x="{num(x)}" y="{num(y)}" width="{num(w)}" height="{num(h)}"',
    ]
    if rx is not None:
        parts.append(f' rx="{num(rx)}"')
    if fill is not None:
        parts.append(f' fill="{fill}"')
    if stroke is not None:
        parts.append(f' stroke="{stroke}"')
    if sw is not None:
        parts.append(f' stroke-width="{num(sw)}"')
    if opacity is not None:
        parts.append(f' opacity="{num(opacity)}"')
    if extra:
        parts.append(" " + extra)
    parts.append("/>")
    return "".join(parts)


def circle(
    cx: float,
    cy: float,
    r: float,
    *,
    fill: str | None = None,
    stroke: str | None = None,
    sw: float | None = None,
    opacity: float | None = None,
    extra: str = "",
) -> str:
    parts = [f'<circle cx="{num(cx)}" cy="{num(cy)}" r="{num(r)}"']
    if fill is not None:
        parts.append(f' fill="{fill}"')
    else:
        parts.append(' fill="none"')
    if stroke is not None:
        parts.append(f' stroke="{stroke}"')
    if sw is not None:
        parts.append(f' stroke-width="{num(sw)}"')
    if opacity is not None:
        parts.append(f' opacity="{num(opacity)}"')
    if extra:
        parts.append(" " + extra)
    parts.append("/>")
    return "".join(parts)


def text(
    x: float,
    y: float,
    content: str,
    *,
    fill: str,
    size: float,
    anchor: str = "start",
    spacing: float | None = None,
    weight: int | None = None,
    opacity: float | None = None,
    extra: str = "",
) -> str:
    parts = [
        f'<text x="{num(x)}" y="{num(y)}" fill="{fill}" font-family="{FONT}" ',
        f'font-size="{num(size)}" text-anchor="{anchor}" dominant-baseline="middle"',
    ]
    if spacing is not None:
        parts.append(f' letter-spacing="{num(spacing)}"')
    if weight is not None:
        parts.append(f' font-weight="{weight}"')
    if opacity is not None:
        parts.append(f' opacity="{num(opacity)}"')
    if extra:
        parts.append(" " + extra)
    parts.append(f">{esc(content)}</text>")
    return "".join(parts)


def motion(path: str, dur: float, begin: float = 0) -> str:
    begin_attr = f' begin="{num(begin)}s"' if abs(begin) > 1e-6 else ""
    return (
        f'<animateMotion dur="{num(dur)}s" repeatCount="indefinite" '
        f'path="{path}"{begin_attr}/>'
    )


def fade(dur: float, begin: float = 0, values: str = "0;1;1;0", key_times: str = "0;0.1;0.82;1") -> str:
    begin_attr = f' begin="{num(begin)}s"' if abs(begin) > 1e-6 else ""
    return (
        f'<animate attributeName="opacity" values="{values}" keyTimes="{key_times}" '
        f'dur="{num(dur)}s" repeatCount="indefinite"{begin_attr}/>'
    )


def assert_safe(svg: str, max_bytes: int = 900_000) -> None:
    """Reject anything GitHub's image proxy would drop or refuse to paint."""
    lowered = svg.lower()
    for token in ("<script", "javascript:", "@import", "<foreignobject", "<iframe", "<embed", "<image", "<use "):
        if token in lowered:
            raise ValueError(f"unsafe SVG token: {token}")
    if "url(http" in lowered or "url(//" in lowered:
        raise ValueError("external paint server")
    for match in re.finditer(r"""(?:href|xlink:href)\s*=\s*["']([^"']+)["']""", svg, re.I):
        ref = match.group(1)
        if not ref.startswith("#"):
            raise ValueError(f"external reference: {ref}")
    if not any(tag in lowered for tag in ("<animate", "<animatetransform", "<animatemotion")):
        raise ValueError("SVG has no animation")
    size = len(svg.encode("utf-8"))
    if size >= max_bytes:
        raise ValueError(f"SVG is {size} bytes, over the {max_bytes} budget")
    root = ET.fromstring(svg)
    if root.tag != f"{{{SVG_NS}}}svg":
        raise ValueError(f"unexpected root {root.tag}")
    view_box = root.get("viewBox", "")
    width = root.get("width", "")
    if not view_box.startswith("0 0 ") or width != "880":
        raise ValueError(f"expected an 880px banner, got width={width} viewBox={view_box}")
