"""Date-seeded mission of the day.

The same calendar date always rebuilds the same ship, sector, palette, and
motion. The next date does not.
"""

from __future__ import annotations

import colorsys
import random
from dataclasses import dataclass
from datetime import date

from .model import Stats

# Curated offsets. Hue 0 keeps a theme's designed palette; the others swing it
# through teal, amber, violet, and crimson without touching lightness.
HUES = (0, 28, 54, 92, 138, 168, 198, 228, 262, 300, 332)

NAMES = (
    "KORATH",
    "VYREL",
    "AURION",
    "NEXUS",
    "KESTREL",
    "HALCYON",
    "ORPHEUS",
    "VANTAGE",
    "CIPHER",
    "SOLACE",
    "QUASAR",
    "LYRA",
    "THALEN",
    "OBERON",
    "VECTOR",
    "HELIX",
    "AURORA",
    "PRAXIS",
    "TORIN",
    "ZEPHYR",
    "CALDER",
    "OSIRIS",
    "VEGA",
    "PHOEBE",
    "ARGUS",
    "IRIS",
    "COBALT",
    "NOVA",
    "RIVEN",
    "SAIPH",
    "ELYSIUM",
    "KAEL",
    "DRIFT",
    "JUNO",
    "MIRAGE",
    "IONA",
    "HADRIAN",
    "SILVA",
    "EOS",
)

PREFIXES = ("ISV", "CSS", "ARC", "NV")

ANIMATIONS = (
    "circuit",
    "matrix",
    "sonar",
    "synapse",
    "terminal",
    "laser",
    "spectrum",
    "glitch",
    "warp",
    "glyph",
)

# Frozen ink. Rotating these makes labels fail on the panel.
_INK = {"text", "muted"}

LORE: dict[str, dict] = {
    "circuit": {
        "kicker": "REACTOR CORE",
        "status": ("NOMINAL", "CHARGED", "VENTING"),
        "lines": (
            "{total} pulses on the lattice",
            "peak {peak} in the core",
        ),
    },
    "matrix": {
        "kicker": "Q-TRANSMIT",
        "status": ("DECODING", "STREAMING", "LOCKED"),
        "lines": (
            "{total} packets in the burst",
            "{active} carriers still lit",
        ),
    },
    "sonar": {
        "kicker": "DEEP SCAN",
        "status": ("SCANNING", "CONTACT", "TRACKING"),
        "lines": (
            "{active} anomalies on scope",
            "peak return {peak}",
        ),
    },
    "synapse": {
        "kicker": "HIVE MIND",
        "status": ("LINKED", "DREAMING", "SPIKING"),
        "lines": (
            "{total} spikes in the hive",
            "{active} neurons awake",
        ),
    },
    "terminal": {
        "kicker": "SHIP AI",
        "status": ("ONLINE", "BOOTING", "NOMINAL"),
        "lines": (
            "{total} entries in the black box",
            "{active} days recovered",
        ),
    },
    "laser": {
        "kicker": "DEFENCE GRID",
        "status": ("LOCKED", "ARMED", "ACQUIRING"),
        "lines": (
            "{active} targets on the grid",
            "peak lock {peak}",
        ),
    },
    "spectrum": {
        "kicker": "DEEP SIGNAL",
        "status": ("RECEIVING", "TUNED", "AMPLIFY"),
        "lines": (
            "{total} on the carrier",
            "{active} peaks above noise",
        ),
    },
    "glitch": {
        "kicker": "WORMHOLE",
        "status": ("SHEARING", "UNSTABLE", "ANCHORED"),
        "lines": (
            "{active} anchors hold the mouth",
            "{total} ticks displaced",
        ),
    },
    "warp": {
        "kicker": "HYPERSPACE",
        "status": ("WARPING", "INBOUND", "TUNNEL"),
        "lines": (
            "{active} beacons on the lane",
            "{total} light-ticks logged",
        ),
    },
    "glyph": {
        "kicker": "XENOGLOSS",
        "status": ("DECIPHER", "PARTIAL", "CLEAR"),
        "lines": (
            "{active} signs read clear",
            "{total} marks in the codex",
        ),
    },
}


@dataclass(frozen=True)
class Mission:
    stardate: str
    sector: str
    system: str
    ship: str
    ship_name: str
    ai: str
    status: str
    kicker: str
    line: str

    @property
    def banner(self) -> str:
        text = f"{self.sector}  ·  {self.system}  ·  AI {self.ai}  —  {self.line}"
        return text if len(text) <= 78 else text[:75] + "..."


@dataclass(frozen=True)
class Roll:
    day: date
    hue: int
    speed: float
    featured: str
    direction: int
    packets: int
    node_limit: int
    bend: float
    beam_w: float
    matrix_gap: float
    alphabet: str
    glitch: int
    voice: int
    cell_rx: float
    bar_w: float
    arcs: bool
    stardate: str
    sector: str
    system: str
    ship: str
    ship_name: str
    ai: str

    def scale(self, seconds: float) -> float:
        return max(0.4, round(seconds * self.speed, 2))

    def brief(self, animation: str, stats: Stats) -> Mission:
        lore = LORE[animation]
        rng = random.Random(f"{self.day.toordinal()}:{animation}:lore")
        status = lore["status"][rng.randrange(len(lore["status"]))]
        template = lore["lines"][rng.randrange(len(lore["lines"]))]
        line = template.format(
            total=stats.total,
            active=stats.active_days,
            peak=stats.peak_count,
            ship=self.ship,
            system=self.system,
            sector=self.sector,
            ai=self.ai,
        )
        return Mission(
            stardate=self.stardate,
            sector=self.sector,
            system=self.system,
            ship=self.ship,
            ship_name=self.ship_name,
            ai=self.ai,
            status=status,
            kicker=lore["kicker"],
            line=line,
        )


def _raw_cycle(cycle: int) -> list[str]:
    order = list(ANIMATIONS)
    random.Random(cycle).shuffle(order)
    return order


def cycle_order(cycle: int) -> list[str]:
    """One permutation of the ten systems for a 10-day block.

    If this block would open on the same system the previous block closed on,
    the first two days swap so the lineup never repeats overnight.
    """
    order = _raw_cycle(cycle)
    if cycle > 0 and order[0] == _raw_cycle(cycle - 1)[-1]:
        order[0], order[1] = order[1], order[0]
    return order


def featured_on(day: date) -> str:
    """System for this UTC date. Each system appears once per 10-day cycle."""
    days = (day - date(1970, 1, 1)).days
    return cycle_order(days // 10)[days % 10]


def roll_for(day: date | None = None) -> Roll:
    day = day or date.today()
    rng = random.Random(day.toordinal() * 17 + 12)
    picked = rng.sample(NAMES, 4)
    ship_name, sector_name, system_name, ai_name = picked
    doy = day.timetuple().tm_yday
    hue = HUES[rng.randrange(len(HUES))]
    speed = round(rng.uniform(0.82, 1.22), 2)
    rng.randrange(len(ANIMATIONS))  # old featured draw; lineup no longer uses this stream
    return Roll(
        day=day,
        hue=hue,
        speed=speed,
        featured=featured_on(day),
        direction=rng.choice((1, -1)),
        packets=rng.choice((2, 3, 4)),
        node_limit=rng.choice((12, 16, 18)),
        bend=rng.choice((18.0, 26.0, 34.0)) * rng.choice((1.0, -1.0)),
        beam_w=rng.choice((92.0, 118.0, 146.0)),
        matrix_gap=rng.choice((0.1, 0.18, 0.3)),
        alphabet=rng.choice(("hex", "bin", "sym")),
        glitch=rng.randrange(3),
        voice=rng.randrange(3),
        cell_rx=rng.choice((1.6, 2.4, 3.5)),
        bar_w=rng.choice((0.42, 0.55, 0.7)),
        arcs=rng.choice((True, False)),
        stardate=f"SD {day.year % 100}{doy:03d}.{day.day % 10}",
        sector=f"SECTOR {sector_name}-{rng.randint(1, 9)}",
        system=system_name,
        ship=f"{rng.choice(PREFIXES)} {ship_name}",
        ship_name=ship_name,
        ai=ai_name,
    )


def resolve(roll: Roll | None) -> Roll:
    return roll if roll is not None else roll_for()


def _rotate(hex_color: str, degrees: int) -> str:
    if degrees % 360 == 0:
        return hex_color
    raw = hex_color[1:]
    if len(raw) == 3:
        raw = "".join(ch * 2 for ch in raw)
    red, green, blue = (int(raw[i : i + 2], 16) / 255 for i in (0, 2, 4))
    hue, light, sat = colorsys.rgb_to_hls(red, green, blue)
    hue = (hue + degrees / 360.0) % 1.0
    red, green, blue = colorsys.hls_to_rgb(hue, light, sat)
    return "#{:02x}{:02x}{:02x}".format(
        int(round(red * 255)),
        int(round(green * 255)),
        int(round(blue * 255)),
    )


def paint(theme: dict, hue: int) -> dict:
    if hue % 360 == 0:
        return theme
    painted: dict = {}
    for key, value in theme.items():
        if key in _INK:
            painted[key] = value
        elif isinstance(value, str) and value.startswith("#"):
            painted[key] = _rotate(value, hue)
        elif isinstance(value, list):
            painted[key] = [
                _rotate(item, hue) if isinstance(item, str) and item.startswith("#") else item
                for item in value
            ]
        else:
            painted[key] = value
    return painted


def prepare(themes: dict, animation: str, theme_name: str, roll: Roll | None, stats: Stats):
    roll = resolve(roll)
    theme = paint(themes[theme_name], roll.hue)
    return theme, roll, roll.brief(animation, stats)
