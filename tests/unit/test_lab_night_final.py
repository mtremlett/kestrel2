"""The tickets' final words cover every line the tickets and the desk's rules read."""

import re
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, venues
from desk.bars import Source
from desk.lines import LINES, Line
from desk.store import Bar
from lab import universe, universe_broker

DAY = date(2026, 11, 13)


def _bars(line: Line, day: date) -> tuple[Bar, ...]:
    days = venues.sessions(line.venue, day - timedelta(20), day - timedelta(1))
    prices = [Decimal(100 + n % 3) for n in range(len(days))]
    return tuple(Bar(d, p, p, p, p, 1000) for d, p in zip(days, prices, strict=True))


def test_the_final_words_name_a_desk_line_the_night_does_not_list_and_does_not_hold(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The night lists one of the tickets' lines and neither of two of the desk's London lines."""
    night = universe_broker.tickets(universe.UNIVERSE)[0]
    listed = {ln.symbol for ln in universe.UNIVERSE}
    held, missing = [ln for ln in LINES if ln.venue == "LSE" and ln.symbol not in listed][:2]
    monkeypatch.setattr(universe, "REFERENCE_SERIES", universe.REFERENCE_SERIES[:1])
    (tmp_path / bars.LIVE).parent.mkdir(parents=True, exist_ok=True)
    with bars.writing(tmp_path / bars.LIVE, Source.IBKR) as opened:
        opened.daily(held, list(_bars(held, DAY)))

    universe.nightly(tmp_path, DAY, (night,), _bars)

    said = re.findall(r"tickets' lines final:.*", capsys.readouterr().out)[-1]
    assert "not final:" in said
    late = said.split("not final:")[1].strip().split(", ")
    assert missing.symbol in late
    assert held.symbol not in late
