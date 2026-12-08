"""Offline checks for the calendar model and the generated SVG safety rules."""

from __future__ import annotations

import re
import unittest
from datetime import date, timedelta

from contrib_field import circuit, glitch, glyph, laser, matrix, sonar, spectrum, synapse, terminal, warp
from contrib_field.fetch import calendar_from_json
from contrib_field.model import Calendar, Day, select_nodes, streaks
from contrib_field.cards import analyze, render_cards
from contrib_field.roll import ANIMATIONS, featured_on, roll_for
from contrib_field.svg import assert_safe

RENDERERS = (
    circuit.render,
    matrix.render,
    sonar.render,
    synapse.render,
    terminal.render,
    laser.render,
    spectrum.render,
    glitch.render,
    warp.render,
    glyph.render,
)


def _sunday_weekday(when: date) -> int:
    return (when.weekday() + 1) % 7


def make_year(active: dict[str, int] | None = None, weeks: int = 12) -> Calendar:
    start = date(2026, 1, 4)  # a Sunday
    days: list[Day] = []
    active = active or {}
    for offset in range(weeks * 7):
        when = start + timedelta(days=offset)
        count = active.get(when.isoformat(), 0)
        level = 0 if count <= 0 else min(4, 1 + count // 2)
        days.append(Day(when.isoformat(), count, _sunday_weekday(when), offset // 7, level))
    return Calendar("D12rocks", days, reported_total=sum(day.count for day in days))


class ModelTests(unittest.TestCase):
    def test_streaks_skip_gaps_and_keep_yesterday(self):
        start = date(2026, 6, 24)
        counts = {
            date(2026, 6, 24): 3,
            date(2026, 6, 25): 1,
            date(2026, 6, 27): 1,
            date(2026, 9, 27): 2,
            date(2026, 9, 28): 25,
        }
        days = []
        for offset in range(120):
            when = start + timedelta(days=offset)
            days.append(Day(when.isoformat(), counts.get(when, 0), _sunday_weekday(when), offset // 7, 1 if when in counts else 0))
        longest, current = streaks(days)
        self.assertEqual(longest, 2)
        self.assertEqual(current, 0)

    def test_current_streak_survives_an_empty_today(self):
        today = date(2026, 12, 6)
        days = []
        for offset in range(5):
            when = today - timedelta(days=4 - offset)
            count = 0 if when == today else 2
            days.append(Day(when.isoformat(), count, _sunday_weekday(when), 0, 2 if count else 0))
        longest, current = streaks(days)
        self.assertEqual(longest, 4)
        self.assertEqual(current, 4)

    def test_dense_year_keeps_a_readable_constellation(self):
        active = {}
        start = date(2026, 1, 4)
        for offset in range(20 * 7):
            when = start + timedelta(days=offset)
            active[when.isoformat()] = 1 + (offset % 5)
        calendar = make_year(active, weeks=20)
        nodes = select_nodes(calendar.days, limit=16)
        self.assertLessEqual(len(nodes), 16)
        self.assertEqual(nodes, sorted(nodes, key=lambda day: day.date))

    def test_json_roundtrip_levels(self):
        calendar = calendar_from_json(
            {
                "login": "D12rocks",
                "total": 3,
                "days": [
                    {"date": "2026-06-24", "count": 3, "weekday": 3, "week": 28, "level": 4},
                ],
            }
        )
        self.assertEqual(calendar.total, 3)
        self.assertEqual(calendar.days[0].level, 4)


class SvgTests(unittest.TestCase):
    def test_every_animation_is_safe_and_distinct(self):
        calendar = make_year(
            {
                "2026-01-10": 1,
                "2026-01-11": 4,
                "2026-02-02": 9,
                "2026-03-18": 2,
            }
        )
        payloads = []
        for render in RENDERERS:
            for theme in ("dark", "light"):
                svg = render(calendar, theme)
                assert_safe(svg)
                self.assertNotIn("<style", svg.lower())
                self._assert_key_times(svg)
                payloads.append(svg)
        self.assertEqual(len({hash(item) for item in payloads}), len(payloads))

    def test_dense_year_stays_under_the_size_budget(self):
        active = {}
        start = date(2026, 1, 4)
        for offset in range(53 * 7):
            when = start + timedelta(days=offset)
            active[when.isoformat()] = 1 + (offset % 6)
        calendar = make_year(active, weeks=53)
        for render in RENDERERS:
            assert_safe(render(calendar, "dark"))

    def test_all_time_streak_ignores_future_empty_days(self):
        days = {
            "2026-06-24": 3,
            "2026-06-25": 1,
            "2026-06-27": 1,
            "2026-09-27": 2,
            "2026-09-28": 25,
            "2026-12-06": 4,
            "2026-12-07": 0,
            "2026-12-08": 0,
            "2026-12-31": 0,
        }
        record = analyze(days, date(2026, 12, 8))
        self.assertEqual(record.current, 0)
        self.assertEqual(record.longest, 2)
        self.assertEqual(record.longest_start, date(2026, 9, 27))
        self.assertEqual(record.longest_end, date(2026, 9, 28))
        self.assertEqual(record.total, 36)
        self.assertEqual(record.best_count, 25)
        profile = {
            "days": days,
            "commits": 10,
            "prs": 1,
            "issues": 0,
            "repos": 2,
            "stars": 0,
            "languages": [("Python", 1000), ("HTML", 200)],
            "restricted": 0,
        }
        cards = render_cards(profile, "dark", roll_for(date(2026, 12, 8)))
        self.assertEqual(set(cards), {"telemetry", "streak", "languages"})
        for svg in cards.values():
            assert_safe(svg)
            self.assertNotIn("vercel", svg)
            self.assertNotIn("herokuapp", svg)

    def test_ten_day_cycle_shows_each_system_once(self):
        epoch = date(1970, 1, 1)
        start = date(2026, 12, 6)
        offset = (start - epoch).days % 10
        cycle_start = start - timedelta(days=offset)
        cycle = [featured_on(cycle_start + timedelta(days=i)) for i in range(10)]
        nxt = [featured_on(cycle_start + timedelta(days=10 + i)) for i in range(10)]
        self.assertEqual(set(cycle), set(ANIMATIONS))
        self.assertEqual(set(nxt), set(ANIMATIONS))
        self.assertNotEqual(cycle[-1], nxt[0])
        span = [featured_on(start + timedelta(days=i)) for i in range(40)]
        self.assertTrue(all(left != right for left, right in zip(span, span[1:])))
        self.assertEqual(featured_on(start), roll_for(start).featured)

    def test_mission_identity_is_independent_of_the_lineup(self):
        march = roll_for(date(2026, 3, 1))
        december = roll_for(date(2026, 12, 6))
        self.assertEqual(march.ship, "CSS HADRIAN")
        self.assertEqual(march.hue, 28)
        self.assertEqual(december.ship, "CSS OSIRIS")
        self.assertEqual(december.stardate, "SD 26340.6")

    def test_mission_changes_with_the_date_and_stays_put(self):
        calendar = make_year({"2026-01-10": 2, "2026-02-02": 5})
        first = roll_for(date(2026, 3, 1))
        second = roll_for(date(2026, 7, 19))
        again = roll_for(date(2026, 3, 1))
        self.assertEqual(first.ship, again.ship)
        self.assertEqual(first.stardate, again.stardate)
        self.assertNotEqual((first.ship, first.hue, first.featured), (second.ship, second.hue, second.featured))
        self.assertIn(first.featured, ANIMATIONS)
        left = circuit.render(calendar, "dark", first)
        right = circuit.render(calendar, "dark", second)
        same = circuit.render(calendar, "dark", again)
        self.assertNotEqual(left, right)
        self.assertEqual(left, same)
        self.assertIn(first.stardate, left)
        self.assertIn(first.ship, left)

    def test_empty_calendar_still_animates(self):
        calendar = make_year({}, weeks=8)
        for render in RENDERERS:
            assert_safe(render(calendar, "dark"))

    def _assert_key_times(self, svg: str) -> None:
        for match in re.finditer(r'keyTimes="([^"]+)"', svg):
            times = [float(part) for part in match.group(1).split(";")]
            self.assertEqual(times[0], 0.0)
            self.assertEqual(times[-1], 1.0)
            self.assertEqual(times, sorted(times))
            self.assertEqual(len(times), len(set(times)))


class HtmlParserTests(unittest.TestCase):
    def test_snippet(self):
        html = """
        <td data-date="2026-06-24" data-level="4" id="contribution-day-component-3-28"></td>
        <tool-tip for="contribution-day-component-3-28">3 contributions on June 24th.</tool-tip>
        <td data-date="2026-06-25" data-level="0" id="contribution-day-component-4-28"></td>
        <tool-tip for="contribution-day-component-4-28">No contributions on June 25th.</tool-tip>
        """
        import contrib_field.fetch as fetch

        original = fetch._request
        fetch._request = lambda *args, **kwargs: html.encode()
        try:
            calendar = fetch.fetch_html("D12rocks")
        finally:
            fetch._request = original
        self.assertEqual(len(calendar.days), 2)
        by_date = {day.date: day for day in calendar.days}
        self.assertEqual(by_date["2026-06-24"].count, 3)
        self.assertEqual(by_date["2026-06-24"].weekday, 3)
        self.assertEqual(by_date["2026-06-24"].week, 28)
        self.assertEqual(by_date["2026-06-25"].count, 0)


if __name__ == "__main__":
    unittest.main()
