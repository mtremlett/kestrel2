"""Bitcoin's dollar price is kept each night on all seven days, for a known answer and no trade."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import audit, bars, lines, venues
from desk.lines import Line
from desk.store import Bar
from lab import store_hot, universe

SYMBOL, FIRST, NIGHT = "BTC-USD", date(2024, 3, 1), date(2024, 4, 15)  #: Good Friday is inside


def _archive(day: date) -> tuple[Bar, ...]:
    """A made-up market that trades every day, its price a little higher each day."""
    days = [FIRST + timedelta(n) for n in range((day - FIRST).days)]
    prices = [Decimal(60_000 + 100 * n) for n in range(len(days))]
    return tuple(Bar(d, p, p + 50, p - 50, p + 10, 1000) for d, p in zip(days, prices, strict=True))


def test_the_night_keeps_bitcoin_on_all_seven_days_and_no_strategy_can_trade_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Its weekend days are kept and owed; no exchange's days move; no list of lines holds it."""
    #: captured before the patch below shrinks the reference series, so the check sees them all
    studied = (*lines.LINES, *lines.POLLED_LINES, *universe.UNIVERSE, *universe.REFERENCE_SERIES)
    monkeypatch.setattr(universe, "REFERENCE_SERIES", universe.REFERENCE_SERIES[:1])
    asked: list[Line] = []

    def ask(line: Line, day: date) -> tuple[Bar, ...]:
        asked.append(line)
        return _archive(day)

    assert universe.keep_series(tmp_path, NIGHT, ask) == ""
    kept = [line for line in asked if line.symbol == SYMBOL]
    assert len(kept) == 1, "the night does not ask for bitcoin's dollar price"
    bitcoin, other = kept[0], universe.REFERENCE_SERIES[0]

    every = [FIRST + timedelta(n) for n in range((NIGHT - FIRST).days)]
    live, saturday = tmp_path / bars.LIVE, date(2024, 3, 30)
    assert [bar.day for bar in bars.daily(live, bitcoin)] == every, "a weekend day was dropped"
    assert list(venues.sessions(bitcoin.venue, FIRST, every[-1])) == every
    less = [day for day in every if day != saturday]
    assert bitcoin.holes(less, FIRST, every[-1]) == [saturday], "a missing Saturday is a hole"
    assert not audit._audited(live, bitcoin.venue, SYMBOL, "daily")[1]  # noqa: SLF001
    assert SYMBOL not in store_hot.report(live, datetime(2024, 4, 15, 6, tzinfo=UTC))[0]

    #: no other line's days move: the same night still drops another series' weekends, and a
    #: year of each exchange counts as it did
    assert all(bar.day.weekday() < 5 for bar in bars.daily(live, other))
    year = date(2024, 1, 1), date(2024, 12, 31)
    assert [len(venues.sessions(venue, *year)) for venue in ("US", "LSE")] == [252, 254]
    assert sorted(venues.RULES) == ["LSE", "US"], "an exchange the desk waits for was added"

    #: never traded: on no list of lines the desk holds or studies, nor one a strategy's row reads
    assert SYMBOL not in {line.symbol for line in studied}
