"""A tickets' line the broker missed is asked once more before those lines are called final."""

from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from desk import bars, history, venues
from desk.lines import Line
from desk.store import Answer, Bar, Refused
from lab import universe

DAY = date(2026, 11, 13)


def _bars(line: Line, day: date) -> tuple[Bar, ...]:
    """Sessions before the day, no two running at one price."""
    days = venues.sessions(line.venue, day - timedelta(20), day - timedelta(1))
    prices = [Decimal(100 + n % 3) for n in range(len(days))]
    return tuple(Bar(d, p, p, p, p, 1000) for d, p in zip(days, prices, strict=True))


def test_a_tickets_line_the_broker_missed_is_asked_again_before_any_other_line(
    tmp_path: Path,
) -> None:
    listed = {line.symbol: line for line in universe.SP500}
    other, mine = universe.SP500[0], listed["AAPL"]
    asks: list[list[str]] = []

    def broker(lines: Sequence[Line], day: date) -> dict[Line, Answer]:
        asks.append([line.symbol for line in lines])
        if len(asks) in (1, 4):  # the desk's line, then the other: only the first is asked at once
            return {line: Refused(f"{history.GATEWAY_AWAY}: restarting") for line in lines}
        return {line: _bars(line, day) for line in lines}

    def archive(line: Line, day: date) -> tuple[Bar, ...]:
        asks.append([f"archive {line.symbol}"])
        return _bars(line, day)

    universe.nightly(tmp_path, DAY, (other, mine), archive, broker=broker)

    night = [[mine.symbol]] * 2 + [[f"archive {mine.symbol}"], [other.symbol]]
    assert asks[:5] == [*night, [f"archive {other.symbol}"]]
    held = bars.by_day(tmp_path / bars.LIVE, mine)
    assert set(held.values()) == {bars.Source.IBKR}
