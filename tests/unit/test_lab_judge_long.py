"""The ten-month average on a century of month ends, against the board's one luck mark."""

from __future__ import annotations

import inspect
from calendar import monthrange
from collections.abc import Callable, Sequence
from datetime import date
from decimal import Decimal

import numpy as np

from desk.lines import Line
from desk.store import Bar
from lab import judge_long, judge_rung_luck, judge_tries


def test_an_edge_that_passes_on_the_century_does_not_pass_on_21_years_and_no_setting_is_chosen_from_it() -> (  # noqa: E501 - the card names it
    None
):
    """A planted trend the ten-month average catches: 100 years show it, its last 21 do not."""
    moves = np.where((np.arange(1200) // 30) % 2 == 0, 0.02, -0.012)
    moves = moves + 0.035 * np.random.default_rng(1).standard_normal(1200)
    levels = 100 * np.concatenate([[1.0], np.cumprod(1 + moves)])

    def bar(month: int, level: float) -> Bar:
        year, at = 1926 + (month + 6) // 12, (month + 6) % 12 + 1
        value = Decimal(f"{level:.4f}")
        return Bar(date(year, at, monthrange(year, at)[1]), value, value, value, value, 0)

    shares = [bar(i, float(v)) for i, v in enumerate(levels)]
    cash = [bar(i, 100.0) for i in range(len(levels))]

    def door(last: int) -> Callable[[Line], Sequence[Bar]]:
        return lambda line: {"USMKT": shares, "USCASH": cash}[line.symbol][-last:]

    century, recent = judge_long.judged(door(len(levels))), judge_long.judged(door(263))
    filed = dict(judge_rung_luck.LUCK.marks)["mark"]
    assert century.mark == recent.mark == filed == 3.16
    assert century.passes and century.figure > filed
    assert not recent.passes and recent.figure < filed
    assert century.months > 1150 and recent.months <= 253
    assert century.holding < century.figure  #: simply holding the shares, shown beside
    assert century.years < 100 and recent.years > 21  #: what the rule needs to reach the mark
    assert century.tried == recent.tried == judge_tries.Try("ten_month_average", (("months", 10),))
    assert "3.16" in century.line and "holding" in century.line and "years" in century.line
    assert list(inspect.signature(judge_long.judged).parameters) == ["door"]  #: none chosen
