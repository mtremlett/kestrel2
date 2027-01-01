"""The night leaves out, or mends from the broker, a kept pound line's first days in dollars."""

from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from test_store_repair import planted

from desk import bars, store
from desk.lines import POUND, Line, held
from lab import source_audit, universe

DOLLAR = (date(2015, 11, 20), date(2015, 11, 23))
POUNDS = (date(2015, 11, 24), date(2015, 11, 25), date(2015, 11, 26))


def _bar(day: date, close: str) -> store.Bar:
    price = Decimal(close)
    return store.Bar(day, price, price, price, price, 0)


def test_the_night_leaves_out_an_untraded_funds_first_days_kept_in_dollars(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A fund the desk does not trade opens its history on two days at 5.04, then stands at
    3.33 with the pound at 1.51. The broker answers and has nothing before the third day."""
    monkeypatch.setattr(source_audit, "audit", lambda *_: (True, "checked"))
    live, line = tmp_path / bars.LIVE, held("LSE", "ICDU")
    live.parent.mkdir(parents=True, exist_ok=True)
    with bars.writing(live, bars.Source.ARCHIVE) as opened:
        opened.days(POUND, [_bar(day, "1.51") for day in (*DOLLAR, *POUNDS)])
    history = [_bar(day, "5.04") for day in DOLLAR] + [_bar(day, "3.33") for day in POUNDS]
    planted(live, line, history, bars.Source.ARCHIVE)
    assert [bar.day for bar in bars.daily(live, line)] == [*DOLLAR, *POUNDS]

    def broker(lines: Sequence[Line], _: date) -> dict[Line, store.Answer]:
        return {one: () for one in lines}

    universe.nightly(tmp_path, date(2026, 11, 13), universe.SP500[:2], lambda *_: (), broker=broker)
    assert [bar.day for bar in bars.daily(live, line)] == list(POUNDS)
