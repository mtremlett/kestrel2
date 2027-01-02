"""A stretch of days in another unit, given whole in one write (desk.bars_parts, RB-854)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from desk import archive, bars
from desk.lines import Line
from desk.store import Bar

DAYS = [d for d in (date(2000, 6, 1) + timedelta(n) for n in range(30)) if d.weekday() < 5]


def test_a_stretch_given_whole_that_leaves_and_comes_back_over_three_times_is_never_kept(
    tmp_path: Path,
) -> None:
    """MSTR, 12 to 22 June 2000: nine days at a sixteenth of the days either side, filled in one
    write, are each excused by the next. A stretch that comes back is refused whole; a recorded
    split, a move that stays and a 3x fund's real fall land."""
    line = Line("MSTR", "US", "USD", 1)

    def filled(name: str, of: Line, closes: list[str]) -> list[date]:
        path = tmp_path / name / bars.LIVE
        given = [
            Bar(day, Decimal(close), Decimal(close), Decimal(close), Decimal(close), 1000)
            for day, close in zip(DAYS, closes, strict=False)
        ]
        archive.keep_reference(path, of, given)
        return [bar.day for bar in bars.daily(path, of)]

    for name, run in (("nine", 9), ("two", 2)):
        closes = ["100"] * 5 + ["6"] * run + ["100"] * 6
        days = DAYS[: len(closes)]
        assert filled(name, line, closes) == [*days[:5], *days[5 + run :]], name
    sound = DAYS[:14]
    stretch = ["100"] * 5 + ["6"] * 4 + ["100"] * 5
    split = replace(line, splits=frozenset({(DAYS[5], Decimal(16)), (DAYS[9], Decimal("0.06"))}))
    assert filled("split", split, stretch) == sound
    assert filled("stays", line, ["100"] * 5 + ["6"] * 9) == sound
    assert filled("lands", line, ["100"] * 5 + ["6"] * 4 + ["20"] * 5) == sound
    assert filled("longer", line, ["100"] * 2 + ["6"] * 9 + ["100"] * 2) == DAYS[:13]
    between = ["100"] * 5 + ["6"] * 4 + ["100"] * 2 + ["6"] * 4 + ["100"] * 5
    assert filled("between", line, between) == [*DAYS[:5], *DAYS[9:11], *DAYS[15:20]]
    fall = ["100"] * 5 + ["45"] * 4 + ["100"] * 5
    assert filled("geared", replace(line, leverage=3), fall) == sound
