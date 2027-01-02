"""The night asks the broker about a traded line's day nobody traded, standing in dollars."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from desk import bars, store
from desk.bars import Source
from desk.lines import POLLED_LINES, POUND, Line
from desk.store import Bar, Refused
from lab import universe

LINE = next(x for x in POLLED_LINES if x.symbol == "5QQQ")
DAYS = [date(2026, 12, 7) + timedelta(n) for n in range(5)]


def _bar(day: date, close: str, volume: int = 1000) -> Bar:
    price = Decimal(close)
    return Bar(day, price, price, price, price, volume)


def _night(home: Path, answer: store.Answer) -> tuple[str, list[str]]:
    """A night over a store whose third day is in dollars; what it said and what reads after."""
    path = home / bars.LIVE
    path.parent.mkdir(parents=True)
    with bars.writing(path, Source.IBKR) as held:
        held.days(POUND, [_bar(day, "1.333") for day in DAYS])
    week = [_bar(d, c) for d, c in zip(DAYS, "1.46 1.44 2.047 1.65 1.60".split(), strict=True)]
    week[2] = _bar(DAYS[2], "2.047", 0)
    with bars.writing(path, Source.ARCHIVE) as held:
        held.days(LINE, week)
    assert f"{bars.daily(path, LINE)[2].close:.3f}" == "2.047", "the planted day is held"

    def broker(lines: Sequence[Line], day: date) -> dict[Line, store.Answer]:
        assert day > DAYS[2], "asked for the bars up to the doubtful day"
        return {x: answer if x.symbol == LINE.symbol else Refused("not heard") for x in lines}

    said = universe.nightly(home, date(2026, 12, 14), (), lambda *_: (), broker=broker)
    return said, [f"{b.close:.3f}" for b in bars.daily(path, LINE)]


def test_the_night_mends_a_traded_lines_dollar_day_that_nobody_traded(tmp_path: Path) -> None:
    """The broker's price takes the day; none for that day stops it being read; a refusal, or an
    answer that does not reach back past the day, changes nothing and names the line."""
    _, given = _night(tmp_path / "given", (_bar(DAYS[2], "1.54"),))
    assert given == ["1.460", "1.440", "1.540", "1.650", "1.600"]
    _, without = _night(tmp_path / "without", (_bar(DAYS[1], "1.44"), _bar(DAYS[3], "1.65")))
    assert without == ["1.460", "1.440", "1.650", "1.600"]
    for name, answer in (("refused", Refused("no data")), ("short", (_bar(DAYS[3], "1.65"),))):
        said, kept = _night(tmp_path / name, answer)
        assert kept == ["1.460", "1.440", "2.047", "1.650", "1.600"]
        assert f"{LINE.symbol} {DAYS[2]}" in said
