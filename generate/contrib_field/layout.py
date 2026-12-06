"""Shared banner geometry. Every grid animation uses the same stage."""

from __future__ import annotations

from dataclasses import dataclass

from .model import Calendar

WIDTH = 880
HEIGHT = 238
GRID_LEFT = 50.0
GRID_RIGHT_PAD = 24.0
GRID_TOP = 74.0
GRID_BOTTOM = 200.0
FOOTER_Y = 220.0
TITLE_Y = 22.0
MISSION_Y = 40.0
RULE_Y = 52.0
MONTH_Y = 64.0


@dataclass(frozen=True)
class Geom:
    cols: int
    rows: int = 7
    width: int = WIDTH
    height: int = HEIGHT
    left: float = GRID_LEFT
    top: float = GRID_TOP
    bottom: float = GRID_BOTTOM

    @property
    def step_x(self) -> float:
        return (self.width - self.left - GRID_RIGHT_PAD) / max(self.cols, 1)

    @property
    def step_y(self) -> float:
        return (self.bottom - self.top) / self.rows

    @property
    def cell(self) -> float:
        return max(6.0, min(self.step_x - 3.0, self.step_y - 5.0, 13.0))

    @property
    def grid_right(self) -> float:
        return self.left + self.cols * self.step_x

    def origin(self, week: int, weekday: int) -> tuple[float, float]:
        inset_x = (self.step_x - self.cell) / 2
        inset_y = (self.step_y - self.cell) / 2
        return (
            self.left + week * self.step_x + inset_x,
            self.top + weekday * self.step_y + inset_y,
        )

    def center(self, week: int, weekday: int) -> tuple[float, float]:
        x, y = self.origin(week, weekday)
        return x + self.cell / 2, y + self.cell / 2

    def row_center(self, weekday: int) -> float:
        return self.center(0, weekday)[1]


def geom_for(calendar: Calendar) -> Geom:
    return Geom(cols=max(calendar.weeks, 1))
