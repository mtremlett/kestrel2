"""The tickets' lines are said final with their source check, not hours later."""

from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import venues
from desk.lines import Line
from desk.store import Answer, Bar
from lab import universe, universe_broker

DAY = date(2026, 11, 13)


def _bars(line: Line, day: date) -> tuple[Bar, ...]:
    """Sessions before the day, no two running at one price."""
    days = venues.sessions(line.venue, day - timedelta(20), day - timedelta(1))
    prices = [Decimal(100 + n % 3) for n in range(len(days))]
    return tuple(Bar(d, p, p, p, p, 1000) for d, p in zip(days, prices, strict=True))


def test_the_tickets_lines_source_check_is_said_before_any_other_line_is_asked(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    mine = next(ln for ln in universe_broker.tickets(universe.UNIVERSE) if ln.venue == "US")
    other = next(ln for ln in universe.SP500 if not universe_broker.tickets([ln]))
    log: list[str] = []
    before: list[str] = []

    def broker(lines: Sequence[Line], day: date) -> dict[Line, Answer]:
        log.append(capsys.readouterr().out)
        if other in lines:
            before.append("".join(log))
        return {ln: _bars(ln, day) for ln in lines}

    universe.nightly(tmp_path, DAY, (other, mine), _bars, broker=broker)
    assert "tickets' lines final" in before[0]
    # those lines alone: the other line of the night, not yet asked, is in no count
    assert "FRESH-DATA green: 2026-11-12 US: 1 of 1 daily bars from IBKR" in before[0]
