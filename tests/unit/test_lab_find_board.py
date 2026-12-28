"""The board of the search's finds: each judged on days its search never read, under its tries."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from desk import venues
from desk.lines import Line
from desk.store import Bar
from lab import find_board, grid_queue
from lab.grid_finds import Found, Kind
from lab.history_bars import SEALED_TO


def _bars() -> list[Bar]:
    """A climb over ten sessions, by turns of two and three per cent a day, then a fall over
    ten: a buy over the ten-day average is a gain each time, before the seal and after it."""
    close, made = Decimal(100), []
    for n, day in enumerate(venues.sessions("LSE", date(2020, 1, 2), date(2029, 12, 31))):
        up = Decimal("1.02") if n // 20 % 2 else Decimal("1.03")
        close = (close * (up if n % 20 < 10 else 1 / up)).quantize(Decimal("0.0001"))
        made.append(Bar(day, close, close, close, close, 1000))
    return made


def test_a_find_is_judged_on_days_after_its_search_alone_and_under_every_try(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The same find stands with one try, is refused for luck with a thousand million million, and
    waits when no day after its search is held; a pooled list's find is named, never judged."""
    bars, few, many = _bars(), 15, 10**30
    find = Found(Kind.FIND, (10,), "(10,) 2 deep and earns on later years")
    where = {"family": "price_vs_ema_vs_time", "timeframe": "daily", "stop": "fixed"}
    for tries, line in ((few, "LSE-VUSA"), (many, "LSE-ISF"), (few, "funds")):
        path = tmp_path / grid_queue.WAITING_FILE
        grid_queue.add(path, find, tries=tries, line=line, **where)
    lucky, picked, pooled = grid_queue.waiting(path)

    stands = find_board.judged(lucky, bars)
    assert stands.first is not None and stands.first > SEALED_TO and stands.trades >= 30
    assert stands.tries == few
    assert stands.answer == "stands"
    #: the days the search read are not counted: ruined there, the answer is the same
    ruined = [
        Bar(b.day, (p := Decimal(1000 - n % 7)), p, p, p, 1000) if b.day.year < 2025 else b
        for n, b in enumerate(bars)
    ]
    assert find_board.judged(lucky, ruined) == stands
    assert find_board.judged(picked, bars).answer == "refused, luck"
    seen = find_board.judged(lucky, [bar for bar in bars if bar.day <= SEALED_TO])
    assert (seen.trades, seen.answer) == (0, "waits, no day its search never read is held")

    def door(path: Path, sealed: bool = False) -> object:
        assert sealed and path.parent == tmp_path, "the sealed last year is never opened here"

        def read(line: Line) -> Sequence[Bar]:
            return [bar for bar in bars if bar.day <= SEALED_TO and line.symbol == "VUSA"]

        return read

    monkeypatch.setattr("lab.history_bars.Daily", door)
    assert find_board.main([], {"KESTREL2_DATA": str(tmp_path)}) == 0
    said = capsys.readouterr().out.splitlines()
    assert len(said) == 3
    assert "LSE-VUSA" in said[0] and "15 tries" in said[0] and "waits" in said[0]
    assert pooled.line in said[2] and "not judged" in said[2]

    def lacks(line: Line) -> Sequence[Bar]:
        raise ValueError(f"{line.symbol} is not held")

    monkeypatch.setattr("lab.history_bars.Daily", lambda *_, **__: lacks)
    assert find_board.main([], {"KESTREL2_DATA": str(tmp_path)}) == 0
    said = capsys.readouterr().out.splitlines()  #: a line not held stops no other
    assert len(said) == 3 and "not judged, VUSA is not held" in said[0]
