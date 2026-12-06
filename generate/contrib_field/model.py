"""Contribution calendar model, streaks, and the nodes each animation keys off."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, timedelta


MONTHS = (
    "JAN",
    "FEB",
    "MAR",
    "APR",
    "MAY",
    "JUN",
    "JUL",
    "AUG",
    "SEP",
    "OCT",
    "NOV",
    "DEC",
)
WEEKDAYS = ("Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat")

# Official GitHub calendar greens (light and dark, plus the primer scale).
COLOR_LEVEL = {
    "#ebedf0": 0,
    "#eff2f5": 0,
    "#f0f0f0": 0,
    "#161b22": 0,
    "#2d333b": 0,
    "#010409": 0,
    "#9be9a8": 1,
    "#aceebb": 1,
    "#0e4429": 1,
    "#40c463": 2,
    "#4ac26b": 2,
    "#006d32": 2,
    "#30a14e": 3,
    "#2da44e": 3,
    "#26a641": 3,
    "#216e39": 4,
    "#116329": 4,
    "#39d353": 4,
}


def parse_date(iso: str) -> date:
    year, month, day = iso.split("-")
    return date(int(year), int(month), int(day))


def level_from_color(color: str | None, count: int) -> int | None:
    if count <= 0:
        return 0
    if not color:
        return None
    return COLOR_LEVEL.get(color.lower())


def level_from_count(count: int, max_count: int) -> int:
    """Log buckets so a single commit stays visible next to a large day."""
    if count <= 0 or max_count <= 0:
        return 0
    span = math.log1p(count) / math.log1p(max_count)
    if span < 0.25:
        return 1
    if span < 0.5:
        return 2
    if span < 0.75:
        return 3
    return 4


@dataclass(frozen=True)
class Day:
    date: str
    count: int
    weekday: int
    week: int
    level: int

    @property
    def when(self) -> date:
        return parse_date(self.date)


@dataclass
class Stats:
    total: int
    active_days: int
    peak_count: int
    peak_date: str | None
    longest_streak: int
    current_streak: int
    first_date: str | None
    last_date: str | None

    @property
    def peak_label(self) -> str:
        if not self.peak_date or self.peak_count <= 0:
            return "NONE"
        when = parse_date(self.peak_date)
        return f"{self.peak_count} ON {MONTHS[when.month - 1]} {when.day}"

    @property
    def span_label(self) -> str:
        if not self.first_date or not self.last_date:
            return "—"
        start = parse_date(self.first_date)
        end = parse_date(self.last_date)
        return f"{MONTHS[start.month - 1]} {start.year % 100:02d} – {MONTHS[end.month - 1]} {end.year % 100:02d}"


@dataclass
class Calendar:
    login: str
    days: list[Day]
    reported_total: int | None = None

    @property
    def weeks(self) -> int:
        if not self.days:
            return 0
        return max(day.week for day in self.days) + 1

    def columns(self) -> list[list[Day | None]]:
        cols: list[list[Day | None]] = [[None] * 7 for _ in range(self.weeks)]
        for day in self.days:
            if 0 <= day.weekday <= 6 and 0 <= day.week < self.weeks:
                cols[day.week][day.weekday] = day
        return cols

    @property
    def total(self) -> int:
        if self.reported_total is not None:
            return self.reported_total
        return sum(day.count for day in self.days)

    def stats(self) -> Stats:
        return summarize(self)


def summarize(calendar: Calendar) -> Stats:
    days = sorted(calendar.days, key=lambda day: day.date)
    total = calendar.total
    active = [day for day in days if day.count > 0]
    peak = max(days, key=lambda day: day.count) if days else None
    longest, current = streaks(days)
    return Stats(
        total=total,
        active_days=len(active),
        peak_count=peak.count if peak else 0,
        peak_date=peak.date if peak and peak.count else None,
        longest_streak=longest,
        current_streak=current,
        first_date=days[0].date if days else None,
        last_date=days[-1].date if days else None,
    )


def streaks(days: list[Day]) -> tuple[int, int]:
    """Longest run of consecutive active days, and the run touching the end.

    If the final calendar day is still empty (today, before any commit), the
    current run is measured through yesterday so a live streak is not dropped.
    """
    if not days:
        return 0, 0
    ordered = sorted(days, key=lambda day: day.date)
    by_date = {day.when: day.count for day in ordered}
    dates = sorted(by_date)
    longest = 0
    run = 0
    previous: date | None = None
    for current_date in dates:
        if by_date[current_date] > 0 and previous is not None and (current_date - previous).days == 1:
            run += 1
        elif by_date[current_date] > 0:
            run = 1
        else:
            run = 0
        longest = max(longest, run)
        previous = current_date if by_date[current_date] > 0 else None

    cursor = dates[-1]
    if by_date[cursor] <= 0:
        yesterday = cursor - timedelta(days=1)
        if yesterday not in by_date:
            return longest, 0
        cursor = yesterday
    current = 0
    while cursor in by_date and by_date[cursor] > 0:
        current += 1
        cursor -= timedelta(days=1)
    return longest, current


def select_nodes(days: list[Day], limit: int = 16) -> list[Day]:
    """Commits the path-based animations visit.

    A quiet year keeps every active day. A dense year keeps the strongest day
    of each month, then fills remaining slots by count, so the drawing stays
    a constellation instead of a knot.
    """
    active = sorted((day for day in days if day.count > 0), key=lambda day: day.date)
    if len(active) <= limit:
        return active
    by_month: dict[str, Day] = {}
    for day in active:
        key = day.date[:7]
        current = by_month.get(key)
        if current is None or day.count > current.count:
            by_month[key] = day
    chosen = list(by_month.values())
    if len(chosen) > limit:
        chosen = sorted(chosen, key=lambda day: day.count, reverse=True)[:limit]
    chosen_ids = {day.date for day in chosen}
    rest = sorted((day for day in active if day.date not in chosen_ids), key=lambda day: day.count, reverse=True)
    for day in rest:
        if len(chosen) >= limit:
            break
        chosen.append(day)
    chosen.sort(key=lambda day: day.date)
    return chosen


def month_markers(columns: list[list[Day | None]], min_gap: int = 3) -> list[tuple[int, str]]:
    """Month labels, placed on the first column whose earliest day is a new month."""
    markers: list[tuple[int, str]] = []
    previous: str | None = None
    last_index = -99
    for index, column in enumerate(columns):
        present = [day for day in column if day is not None]
        if not present:
            continue
        first = min(present, key=lambda day: day.date)
        key = first.date[:7]
        if key == previous:
            continue
        if index - last_index >= min_gap or not markers:
            markers.append((index, MONTHS[first.when.month - 1]))
            last_index = index
        previous = key
    return markers


def footer_text(stats: Stats) -> str:
    streak = stats.current_streak if stats.current_streak else stats.longest_streak
    streak_word = "STREAK" if stats.current_streak else "BEST STREAK"
    return (
        f"{stats.total} COMMITS"
        f"   ·   {stats.active_days} ACTIVE DAYS"
        f"   ·   PEAK {stats.peak_label}"
        f"   ·   {streak_word} {streak}"
    )
