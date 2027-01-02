"""The night asks the free archive only for what the broker did not give."""

import re
from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, venues
from desk.lines import Line
from desk.store import Answer, Bar, Refused
from lab import universe

FIRST = date(2026, 11, 13)
NEXT = date(2026, 11, 16)


def _bars(line: Line, day: date, scale: int = 1) -> tuple[Bar, ...]:
    """Sessions before the day, a session's price the same whichever night asks for it."""
    days = venues.sessions(line.venue, day - timedelta(20), day - timedelta(1))
    prices = [Decimal(100 + d.toordinal() % 3) / scale for d in days]
    return tuple(Bar(d, p, p, p, p, 1000) for d, p in zip(days, prices, strict=True))


def test_a_line_the_broker_gave_in_full_is_not_asked_of_the_archive(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A refused, a split and a short line are still asked; the full one is kept as the broker's."""
    full, refused, split, short = universe.SP500[:4]
    lines = (full, refused, split, short)
    universe.nightly(tmp_path, FIRST, lines, _bars)
    capsys.readouterr()
    asked: list[Line] = []

    def archive(line: Line, day: date) -> tuple[Bar, ...]:
        asked.append(line)
        return _bars(line, day)

    def broker(wanted: Sequence[Line], day: date) -> dict[Line, Answer]:
        given = {ln: _bars(ln, day, 2 if ln == split else 1) for ln in wanted}
        return {
            ln: Refused("not heard") if ln == refused else found[:-1] if ln == short else found
            for ln, found in given.items()
        }

    universe.nightly(tmp_path, NEXT, lines, archive, broker=broker)
    again = sorted(x.symbol for x in asked if x in lines)  # the reference series aside
    assert again == sorted(x.symbol for x in (refused, split, short))
    newest = _bars(full, NEXT)[-1].day
    assert bars.by_day(tmp_path / bars.LIVE, full)[newest] == bars.Source.IBKR
    assert re.search(r"night: the broker's asks took \d+ s\n", capsys.readouterr().out)
