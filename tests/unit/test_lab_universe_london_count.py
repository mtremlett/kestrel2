"""RB-1219: the night's data line says how many London funds answer."""

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars as store
from desk import venues
from desk.store import Bar
from lab import card_london, history_bars, universe


def test_the_nights_data_line_says_how_many_london_funds_answer(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def ask(_line: object, _day: date) -> tuple[Bar, ...]:
        return ()

    def night() -> str:
        return universe.nightly(tmp_path, date(2026, 10, 1), (universe.SP500[0],), ask)

    listed = {x.symbol: x for x in universe.UNIVERSE if x.venue == "LSE"}
    days = venues.sessions("LSE", date(2026, 9, 1), date(2026, 9, 30))
    one = Decimal(100)
    with store.writing(history_bars.database(tmp_path), store.Source.ARCHIVE) as opened:
        opened.days(listed["VUAG"], [Bar(day, one, one, one, one, 1000) for day in days])

    said = night()
    capsys.readouterr()
    assert card_london.main([], {"KESTREL2_DATA": str(tmp_path)}) == 0
    of = capsys.readouterr().out.split(" London funds")[0]
    assert of.startswith("1 of ")
    assert f"; {of} London funds answer" in said

    def broken(*_: object) -> int:
        raise OSError("the store will not open")

    monkeypatch.setattr(card_london, "main", broken)
    assert "could not tell how many London funds answer: the store will not open" in night()
    monkeypatch.setattr(card_london, "main", lambda *_: 1)
    assert "could not tell how many London funds answer" in night()
