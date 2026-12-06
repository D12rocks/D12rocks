#!/usr/bin/env python3
"""Generate the contribution-field SVGs.

Sources, in order:
  --input calendar.json
  GitHub GraphQL when GITHUB_TOKEN (or GH_TOKEN) is set
  the public contribution page otherwise

Examples:
  python generate/build.py --out dist
  GITHUB_TOKEN=... python generate/build.py --login D12rocks --out dist
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from contrib_field import circuit, glitch, laser, matrix, sonar, spectrum, synapse, terminal
from contrib_field.fetch import FetchError, dump_calendar, load_calendar
from contrib_field.svg import assert_safe

RENDERERS = (
    ("circuit", circuit.render),
    ("matrix", matrix.render),
    ("sonar", sonar.render),
    ("synapse", synapse.render),
    ("terminal", terminal.render),
    ("laser", laser.render),
    ("spectrum", spectrum.render),
    ("glitch", glitch.render),
)
THEMES = ("dark", "light")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build contribution-field SVGs")
    parser.add_argument("--login", default=None, help="GitHub login (default: GITHUB_LOGIN or D12rocks)")
    parser.add_argument("--token", default=None, help="GitHub token (default: GITHUB_TOKEN)")
    parser.add_argument("--input", dest="source_file", help="Normalized calendar JSON")
    parser.add_argument("--dump", help="Write the normalized calendar JSON")
    parser.add_argument("--out", default="dist", help="Directory for SVG files")
    parser.add_argument("--only", default="", help="Comma-separated animation names")
    args = parser.parse_args()

    import os

    login = args.login or os.environ.get("GITHUB_LOGIN") or os.environ.get("GITHUB_REPOSITORY_OWNER") or "D12rocks"
    try:
        calendar, source = load_calendar(login, token=args.token, source_file=args.source_file)
    except FetchError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    stats = calendar.stats()
    print(
        f"source={source} login={calendar.login} days={len(calendar.days)} "
        f"commits={stats.total} active={stats.active_days} "
        f"peak={stats.peak_label} streak={stats.current_streak}/{stats.longest_streak}"
    )
    if args.dump:
        dump_calendar(calendar, args.dump)
        print(f"wrote {args.dump}")

    selected = {name.strip() for name in args.only.split(",") if name.strip()}
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for name, render in RENDERERS:
        if selected and name not in selected:
            continue
        for theme in THEMES:
            svg = render(calendar, theme)
            assert_safe(svg)
            path = out_dir / f"{name}-{theme}.svg"
            path.write_text(svg, encoding="utf-8")
            written.append(path)
            print(f"  {path.name:24} {path.stat().st_size:7} bytes")
    if not written:
        print("error: nothing generated", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
