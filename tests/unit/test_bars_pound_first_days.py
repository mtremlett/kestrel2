"""A history given whole, in one write, keeps none of its first days given in dollars (RB-919)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import archive, bars
from desk.lines import LINES, POUND, Line
from desk.store import Bar

BY = {line.symbol: line for line in LINES}
DAY = date(2026, 12, 7)  #: a Monday
DAYS = [DAY + timedelta(n) for n in (0, 1, 2, 3, 4, 7, 8)]


def _bars(closes: str) -> list[Bar]:
    return [Bar(d, *(Decimal(c),) * 4, 1000) for d, c in zip(DAYS, closes.split(), strict=True)]


def test_a_history_given_whole_keeps_none_of_its_first_days_in_dollars(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """IITU's first two days arrive in dollars (the pound at 1.5) in the same write as its pound
    days: they are not kept and are named, the pound days are kept, and a history with a true
    move of a fifth is kept whole."""
    live = tmp_path / bars.LIVE
    with bars.writing(live, bars.Source.IBKR) as held:
        held.days(POUND, _bars("1.5 1.5 1.5 1.5 1.5 1.5 1.5"))
    archive.keep_reference(live, BY["VUAG"], _bars("100 100 120 120 120 120 120"))
    assert [b.day for b in bars.daily(live, BY["VUAG"])] == DAYS
    capsys.readouterr()

    archive.keep_reference(live, BY["IITU"], _bars("150 150 100 100 100 100 100"))

    assert [b.day for b in bars.daily(live, BY["IITU"])] == DAYS[2:]
    told = capsys.readouterr().err.splitlines()
    for day in DAYS[:2]:
        assert any("IITU" in x and str(day) in x and "pound" in x for x in told), told


def test_the_unit_is_the_held_days_or_that_of_the_more_and_only_a_plain_pound_line_is_judged(
    tmp_path: Path,
) -> None:
    """Each fill gives a close or `-` (no bar) for each day, over the broker's held first day if
    any; `1` marks a day read back at the close given."""
    fund, archived, broker = BY["IITU"], bars.Source.ARCHIVE, bars.Source.IBKR
    moved = replace(fund, real_moves=frozenset({(DAYS[2], Decimal(100))}))
    first = "150 150 100 100 100 100 100"
    cases: tuple[tuple[str, Line, bars.Source, str, str, str], ...] = (
        ("first days in pounds", fund, archived, "", "100 100 150 150 150 150 150", "0011111"),
        ("the middle", fund, archived, "", "100 100 150 150 100 100 100", "1100111"),
        ("the last", fund, archived, "", "100 100 100 100 100 150 150", "1111100"),
        ("as many", fund, archived, "", "150 150 150 100 100 100 -", "0000000"),
        ("a held day", fund, archived, "100", "- 150 150 150 150 100 100", "0000011"),
        ("pence between", fund, archived, "", "150 150 10000 100 100 100 100", "0001111"),
        ("on record", moved, archived, "", first, "1111111"),
        ("geared", BY["3LGO"], archived, "", first, "1111111"),
        ("dollars", BY["AAPL"], archived, "", first, "1111111"),
        ("the broker's", fund, broker, "", first, "1111111"),
    )
    for n, (name, line, source, held, given, want) in enumerate(cases):
        live = tmp_path / str(n) / bars.LIVE
        with bars.writing(live, broker) as round_:
            round_.days(POUND, _bars("1.5 1.5 1.5 1.5 1.5 1.5 1.5"))
            round_.days(line, _bars("100 1 1 1 1 1 1")[:1] if held else [])
        closes = given.replace("-", "1").split()
        answer = [
            b for b, c in zip(_bars(" ".join(closes)), given.split(), strict=True) if c != "-"
        ]
        with bars.writing(live, source) as round_:
            round_.days(line, answer)
        have = {b.day: b.close for b in bars.daily(live, line)}
        got = "".join("1" if have.get(b.day) == b.close else "0" for b in _bars(" ".join(closes)))
        assert got == want, name


def test_a_fall_with_over_twenty_days_either_side_is_kept_and_a_withdrawn_dollar_day_is_noted(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A fall by the pound's own rate with 21 days either side is no currency: all are kept. 20
    first days so are refused, and the one of them already withdrawn is a note, no fault."""
    days = [d for d in (date(2026, 9, 1) + timedelta(n) for n in range(90)) if d.weekday() < 5][:42]
    live, line = tmp_path / bars.LIVE, BY["IITU"]

    def history(high: int) -> list[Bar]:
        closes = ["150"] * high + ["100"] * (42 - high)
        return [Bar(d, *(Decimal(c),) * 4, 1000) for d, c in zip(days, closes, strict=True)]

    with bars.writing(live, bars.Source.IBKR) as held:
        held.days(POUND, [Bar(d, *(Decimal("1.5"),) * 4, 1) for d in days])
    archive.keep_reference(live, BY["VUAG"], history(21))
    assert len(bars.daily(live, BY["VUAG"])) == 42
    archive.keep_reference(live, line, history(20)[:1])
    with bars.writing(live, bars.Source.ARCHIVE) as held:
        held.daily(line, [], withdrawn=days[:1])
    capsys.readouterr()

    archive.keep_reference(live, line, history(20))

    assert [b.day for b in bars.daily(live, line)] == days[20:]
    told = capsys.readouterr().err.splitlines()
    assert sorted(x.split()[0] for x in told) == ["FAULT"] * 19 + ["doubted"], told
