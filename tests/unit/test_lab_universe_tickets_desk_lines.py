"""The night's final words cover the desk's own lines, listed by the night or not."""

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, venues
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
    """Two of the desk's London lines are off the night's list: only the one not held is named."""
    for name in ("FUNDS_ADJUSTED", "SHARES_ADJUSTED", "LONDON_ADJUSTED", "REFERENCE_SERIES"):
        monkeypatch.setattr(universe, name, ())
    own = {line.symbol: line for line in LINES if line.venue == "LSE"}
    held, lacking = own["VUAG"], own["5QQQ"]
    universe.keep(tmp_path / bars.LIVE, DAY, [held], _bars)
    listed = universe_broker.tickets(universe.UNIVERSE)[:1]
    assert listed and held not in listed and lacking not in listed

    universe.nightly(tmp_path, DAY, listed, _bars)

    out = capsys.readouterr().out
    final = [row for row in out.splitlines() if row.startswith("tickets' lines final")]
    assert len(final) == 1
    assert "5QQQ" in final[0], "a desk line with no last trading day is named"
    assert "VUAG" not in final[0], "a desk line that is held is not named"
