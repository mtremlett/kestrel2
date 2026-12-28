"""Every stretch of a pound fund kept in dollars is asked again and made pounds, by one command."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, store_repair
from desk.bars import Source
from desk.lines import POUND, Line, held
from desk.store import Bar

DAYS = [d for d in (date(2015, 11, 16) + timedelta(n) for n in range(21)) if d.weekday() < 5]
DOLLARS = {"IITU": range(4), "IUSU": range(5, 8)}  #: the days each fund is kept in dollars


def _bar(day: date, close: str) -> Bar:
    price = Decimal(close)
    return Bar(day, price, price, price, price, 1000)


def _store(home: Path) -> Path:
    """IITU opens in dollars, IUSU slips into them for three days; VUAG rallies by the pound's
    rate and stays, 3TSL is geared: those two are left alone."""
    home.mkdir()
    store = home / "bars.db"
    with bars.writing(store, Source.ARCHIVE) as round_:
        round_.days(POUND, [_bar(d, "1.5100") for d in DAYS])
    high = DOLLARS | {"VUAG": range(9, len(DAYS)), "3TSL": range(5, 8)}
    with bars.writing(store, Source.STOOQ_DAILY) as round_:
        for name, up in high.items():
            rows = [_bar(d, "6.04" if n in up else "4.00") for n, d in enumerate(DAYS)]
            round_.days(held("LSE", name), rows)
    return store


def _closes(store: Path, symbol: str) -> list[Decimal]:
    return [bar.close for bar in bars.daily(store, held("LSE", symbol))]


def test_every_stretch_kept_in_dollars_is_made_pounds_and_a_line_the_broker_lacks_is_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """No words tells, WRITE writes; only the scan's own lines are asked, a dollar day not
    answered is turned at that day's rate, a pound day not answered stays, and a fund the broker
    refuses stays whole and is named, the other still mended."""
    from desk import store_dollars

    asked: list[str] = []

    def ask(line: Line, first: date, last: date) -> Sequence[Bar]:
        asked.append(line.symbol)
        unanswered = (DAYS[6], DAYS[9])
        return [_bar(d, "4.0100") for d in DAYS if first <= d <= last and d not in unanswered]

    store = _store(tmp_path / "a")
    before = {name: _closes(store, name) for name in (*DOLLARS, "VUAG", "3TSL")}
    assert store_dollars.main(store, [], ask) == 0
    told = capsys.readouterr().out
    assert "WOULD CHANGE IITU" in told and "WOULD CHANGE IUSU" in told
    assert sorted(set(asked)) == ["IITU", "IUSU"], "a line not in dollars was asked"
    assert before == {name: _closes(store, name) for name in before}, "told, not written"

    assert store_dollars.main(store, ["WRITE"], ask) == 0
    assert store_repair.dollar_lines(store) == {}
    for name, span in DOLLARS.items():
        closes = _closes(store, name)
        assert len(closes) == len(DAYS), "no day lost"
        assert all(Decimal("3.99") <= close <= Decimal("4.02") for close in closes), name
        assert all(closes[n] == Decimal("4.0100") for n in span if n != 6), name
    assert _closes(store, "IUSU")[6] == Decimal("4.0000"), "6.04 over that day's 1.51"
    assert _closes(store, "IUSU")[9] == Decimal("4.0000"), "a pound day unanswered stays"
    asked.clear()
    assert store_dollars.main(store, ["WRITE"], ask) == 0 and asked == [], "nothing left to ask"

    def half(line: Line, first: date, last: date) -> Sequence[Bar]:
        return [] if line.symbol == "IITU" else ask(line, first, last)

    store = _store(tmp_path / "b")
    assert store_dollars.main(store, ["WRITE"], half) == 1
    said = capsys.readouterr()
    assert "IITU" in said.err and "unanswered" in said.err
    assert _closes(store, "IITU") == before["IITU"], "a refusal changes nothing"
    assert set(store_repair.dollar_lines(store)) == {("LSE", "IITU")}, "the other is mended"
    assert store_dollars.main(store, ["RIGHT"], ask) == 1, "any other word is refused"

    def dollars(*_: object) -> Sequence[Bar]:
        return [_bar(d, "6.04") for d in DAYS[:4]]

    assert store_dollars.main(store, ["WRITE"], dollars) == 1
    assert "STILL IN DOLLARS LSE IITU" in capsys.readouterr().err
