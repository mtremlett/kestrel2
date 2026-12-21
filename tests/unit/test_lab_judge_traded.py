"""RB-400: each strategy judged again on the London lines he would hold, in pounds."""

from __future__ import annotations

import runpy
import sys
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest

from desk import orders
from desk.lines import TAG, Line
from desk.store import Bar
from desk.venues import sessions
from lab import history_bars, judge_costs, judge_kept, judge_standin
from lab import judge_board as jb
from lab import judge_traded as jt
from lab.judge_book import FULL
from lab.judge_strategies import KINDS

FIRST, LAST = date(2016, 1, 4), date(2025, 12, 31)
LISTED = date(2017, 2, 1)  #: London begins once the US funds have the year the rule looks back on
HOLDS = "dual momentum"  #: holds US shares alone while they beat cash and developed shares
WHOLE = [FULL] + [0] * (KINDS - 1)  #: all of the account in US shares
Door = Callable[[Line], Sequence[Bar]]
Rates = dict[date, Decimal]


def _bars(days: Sequence[date], closes: Sequence[float]) -> list[Bar]:
    return [Bar(d, *(Decimal(str(round(c, 6))),) * 4, 0) for d, c in zip(days, closes, strict=True)]


def _years(day: date) -> float:
    return (day - FIRST).days / 365.25


def _planted(
    fall: float, begins: dict[str, date] | None = None, rising: int = 1, apart: float = 0.0
) -> tuple[Door, Rates]:
    """The first `rising` kinds up 6% a year in dollars, the others flat, and a dollar that loses
    `fall` a year against the pound; each London line is its US fund's worth, in its currency, but
    XMWX, which grows `apart` a year more than its fund."""
    rates = {
        d: Decimal(str(round(0.8 * (1 - fall) ** _years(d), 8)))
        for d in (FIRST + timedelta(n) for n in range((LAST - FIRST).days + 1))
    }
    held: dict[str, list[Bar]] = {}
    for kind, (us, london) in enumerate(zip(jb.funds(), jt.london(), strict=True)):
        yearly = 1.06 if kind < rising else 1.0
        days = sessions("US", FIRST, LAST)
        held[us.symbol + TAG] = _bars(days, [100 * yearly ** _years(d) for d in days])
        days = sessions("LSE", (begins or {}).get(london.symbol, LISTED), LAST)
        pounds = [float(rates[d]) if london.currency == "GBP" else 1.0 for d in days]
        if london.symbol == "XMWX":
            yearly += apart
        worth = [100 * yearly ** _years(d) * r for d, r in zip(days, pounds, strict=True)]
        held[london.symbol] = _bars(days, worth)
    return _door(held), rates


def _door(held: dict[str, list[Bar]]) -> Door:
    """The price door on these bars: a line it lacks is refused by name, as the store's is."""

    def door(line: Line) -> Sequence[Bar]:
        if line.symbol not in held:
            raise ValueError(f"{line.symbol}: no bar held")
        return held[line.symbol]

    return door


def _changed(door: Door, line: str, bars: list[Bar]) -> Door:
    """The same door with one line's bars put in place of its own, or added."""
    return lambda asked: bars if asked.symbol == line else door(asked)


def test_a_dollar_edge_the_currency_eats_is_seen_beside_it_and_gets_no_ticket() -> None:
    """The known answer: 6% a year in dollars while the dollar loses 7% a year is about 1.4% lost
    in pounds; with the dollar still, the same strategy earns nearly its 6% and is let through."""
    door, rates = _planted(fall=0.07)
    eaten = jt.read(HOLDS, door, rates)
    assert isinstance(eaten, jt.Traded)
    assert eaten.dollars == pytest.approx(0.06, abs=0.004)
    assert eaten.pounds == pytest.approx(1.06 * 0.93 - 1, abs=0.004)
    assert eaten.currency == pytest.approx(1.06 * 0.93 - 1.06, abs=0.004)
    assert abs(eaten.costs) < 0.002 and abs(eaten.tracking) < 0.002
    said = eaten.words()
    assert said.index("in dollars") < said.index("in pounds")
    assert f"{eaten.dollars:.2%}" in said and f"{eaten.pounds:.2%}" in said
    assert f"currency {eaten.currency * 100:+.2f}, costs" in said and orders.BROKER in said
    with pytest.raises(ValueError, match=f"{HOLDS}: no paper ticket.*in pounds"):
        jt.bought(HOLDS, WHOLE, door, rates)
    door, rates = _planted(fall=0.0)
    still = jt.read(HOLDS, door, rates)
    assert isinstance(still, jt.Traded)
    assert still.pounds == pytest.approx(still.dollars, abs=0.004)
    vusa = jt.london()[0]
    assert jt.bought(HOLDS, WHOLE, door, rates) == ((vusa, door(vusa)[-1], FULL),)


def test_a_line_priced_in_dollars_and_one_in_pounds_are_each_converted_once() -> None:
    """Every kind held in turn on the same worth: a line quoted in dollars and one in pounds give
    the same figure in pounds, so neither the rate is missed nor charged twice."""
    door, rates = _planted(fall=0.05)
    asks = np.zeros((len(door(jt.london()[0])), 1), dtype=np.int64)
    asks[1:] = 9_000
    got = {}
    for kind in (1, 2):  #: XMWX in pounds, EIMI in dollars, each flat in dollars
        line = jt.london()[kind]
        book = jt.in_pounds([line], [door(line)], asks, rates)
        got[line.currency] = book.gain
    assert set(got) == {"GBP", "USD"}
    assert got["GBP"] == pytest.approx(got["USD"], rel=0.01) and got["USD"] < 0


def test_the_london_close_is_traded_on_the_last_us_close_before_it_never_the_same_days() -> None:
    """New York closes after London, so a London day holds the decision of an earlier US day."""
    us = [date(2025, 7, 2), date(2025, 7, 3), date(2025, 7, 7)]  #: the 4th is a US holiday
    decided = np.array([[1], [2], [3]], dtype=np.int64)
    london = [date(2025, 7, d) for d in (2, 3, 4, 7, 8)]
    assert jt.asked(us, decided, london).ravel().tolist() == [0, 1, 2, 2, 3]


def test_a_line_with_no_or_too_short_a_history_is_not_judged_by_name_and_gets_no_ticket() -> None:
    """Never filled in: the row names the line and why, and no ticket is made of it; a strategy
    that never holds that line is judged without it."""
    late = date(2023, 1, 3)
    whole, rates = _planted(0.0, {"XMWX": late}, rising=2, apart=0.03)

    def without(line: Line) -> Sequence[Bar]:
        if line.symbol == "XMWX":
            raise ValueError("XMWX: no bar held")
        return whole(line)

    short = f"XMWX holds {len(sessions('LSE', late, LAST))} sessions from {late}"
    for door, why in ((whole, short), (without, "XMWX: no bar held")):
        got = jt.read("ten-month average", door, rates)  #: it holds both that rise
        assert isinstance(got, jt.NotJudged)
        assert "in pounds NOT JUDGED" in got.words() and why in got.words()
        with pytest.raises(ValueError, match="ten-month average: no paper ticket.*NOT JUDGED"):
            jt.bought("ten-month average", WHOLE, door, rates)
        assert isinstance(jt.read(HOLDS, door, rates), jt.Traded)  #: US shares alone


def test_a_us_fund_stands_in_only_inside_the_tolerance_and_says_how_many_sessions() -> None:
    """XMWX begun in 2023, its US fund the same worth: judged, near the figure its own whole history
    gives, and the row says the sessions that are the fund's. One that grows 3% a year faster than
    its fund is refused with that figure, never let in."""
    late, name = date(2023, 1, 3), "ten-month average"
    door, rates = _planted(0.05, {"XMWX": late}, rising=2)
    got = jt.read(name, door, rates)
    own = jt.read(name, *_planted(0.05, rising=2))
    assert isinstance(got, jt.Traded) and isinstance(own, jt.Traded)
    assert got.pounds == pytest.approx(own.pounds, abs=0.001) and got.first == own.first
    before = len(sessions("LSE", got.first, late)) - 1
    said = [note for note in got.notes if note.startswith("STAND-IN")]
    assert len(said) == 1 and not any("STAND-IN" in note for note in own.notes)
    count = int(said[0].split()[1])
    assert (
        before - 40 <= count <= before and "sessions of XMWX" in said[0] and said[0] in got.words()
    )
    far = jt.read(name, *_planted(0.05, {"XMWX": late}, rising=2, apart=0.03))
    assert isinstance(far, jt.NotJudged) and "-2.8" in far.why and "at most 1%" in far.why


def test_a_paying_lines_dividends_are_counted_or_said_not_to_be() -> None:
    """VUSA paying 2% a year out: read as traded the row says its dividends are not counted; with
    its dividends in, the figure is that 2% higher and nothing is said."""
    door, rates = _planted(0.0)
    vusa = door(jt.london()[0])
    paid = [replace(b, close=b.close * Decimal(0.98 ** _years(b.day))) for b in vusa]
    without = _changed(door, "VUSA", paid)
    low = jt.read(HOLDS, without, rates)
    full = jt.read(HOLDS, _changed(without, "VUSA" + TAG, list(vusa)), rates)
    assert isinstance(low, jt.Traded) and isinstance(full, jt.Traded)
    assert low.notes == ("VUSA's dividends not counted",) and full.notes == ()
    assert full.pounds - low.pounds == pytest.approx(0.021, abs=0.002)


def test_a_day_priced_in_dollars_is_left_out_and_a_real_fall_is_not() -> None:
    """One close of a pound line given in dollars, as the archive gives XMWX's of 22 December 2025:
    left out and said, the figure as without it, even on the last day, which prices a ticket. A
    real 10% day stays."""
    door, rates = _planted(0.0)
    line, clean = jt.london()[0], list(door(jt.london()[0]))
    wrong = list(clean)
    for n in (0, 700, len(clean) - 1):
        wrong[n] = replace(clean[n], close=clean[n].close / rates[clean[n].day])
    assert judge_standin.dollar_days(line, wrong, rates) == tuple(
        clean[n].day for n in (0, 700, len(clean) - 1)
    )
    assert judge_standin.dollar_days(jt.london()[2], wrong, rates) == ()  #: quoted in dollars
    fell = [
        replace(b, close=b.close * Decimal("0.9")) if n > 700 else b for n, b in enumerate(clean)
    ]
    assert judge_standin.dollar_days(line, fell, rates) == ()
    middle = _changed(door, "VUSA", [*clean[:700], wrong[700], *clean[701:]])
    got, true = jt.read(HOLDS, middle, rates), jt.read(HOLDS, door, rates)
    assert isinstance(got, jt.Traded) and isinstance(true, jt.Traded)
    assert got.pounds == pytest.approx(true.pounds, abs=0.0005)
    assert "1 days of VUSA priced in dollars left out" in got.words()


def test_the_gap_is_split_into_currency_costs_and_tracking_that_add_up_to_it() -> None:
    """A dollar losing 5% a year and an XMWX that grows 1% a year more than its fund: the currency
    takes its own share, the line's tracking gives its own, and the three are the whole gap."""
    door, rates = _planted(0.05, rising=2, apart=0.01)
    got = jt.read("ten-month average", door, rates)
    assert isinstance(got, jt.Traded)
    gap = got.pounds - got.dollars
    assert got.currency + got.costs + got.tracking == pytest.approx(gap, abs=1e-12)
    assert got.currency < -0.005 and got.costs < 0 < got.tracking
    for name, part in (
        ("currency", got.currency),
        ("costs", got.costs),
        ("tracking", got.tracking),
    ):
        assert f"{name} {part * 100:+.2f}" in got.words()


def test_the_boards_row_keeps_its_own_words_and_takes_the_traded_lines_after_them() -> None:
    """Shown beside the first: each strategy's row is as the board gave it, then the second figure;
    the holding row, a row without holdings and the board's verdict words are left alone."""
    door, rates = _planted(0.07)
    rows = (f"{HOLDS}: luck no (mark 3.16); final: refused by luck; judged 2026-12-21", "holding x")
    first, holding = jt.beside(rows, door, lambda: rates)
    assert first == f"{rows[0]}; {jt.read(HOLDS, door, rates).words()}"
    assert holding == rows[1]

    def lacks() -> Rates:
        raise LookupError("no pound held")

    first, holding = jt.beside(rows, door, lacks)  #: the board's own words are never lost to it
    assert first == f"{rows[0]}; on the London lines in pounds NOT JUDGED: no pound held"
    assert holding == rows[1]


def test_a_gain_the_least_commission_eats_at_the_rungs_tenth_size_gets_no_ticket(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Two lines trimmed a little every day, each trim paying the least commission: at full size
    the 6% a year outlasts it with every cost doubled; at the costs rung's tenth it does not, so no
    ticket. With no least commission the same tenth still gains: that floor alone decides."""
    whole, rates = _planted(0.0, rising=2)

    def door(line: Line) -> Sequence[Bar]:  #: London in shares of under a pound, so trims are daily
        bars = whole(line)
        small = line.venue == "LSE"
        return [replace(b, close=b.close / 100) for b in bars] if small else bars

    name = "ten-month average"
    got = jt.read(name, door, rates)
    assert isinstance(got, jt.Traded) and got.doubled > 0.005 and not got.clears
    assert f"doubled costs {got.doubled:.2%}" in got.words()
    with pytest.raises(ValueError, match=f"{name}: no paper ticket"):
        jt.bought(name, WHOLE, door, rates)
    monkeypatch.setattr(jt, "LONDON_COSTS", replace(jt.LONDON_COSTS, minimum=0))
    free = jt.read(name, door, rates)
    assert isinstance(free, jt.Traded) and free.clears


def test_only_a_lack_is_not_judged_and_a_fault_in_the_code_is_loud(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A pound with no rate at the window's end is a named lack; a fault inside the book is not
    dressed as one."""
    door, rates = _planted(0.0)
    got = jt.read(HOLDS, door, {day: rate for day, rate in rates.items() if day < LAST})
    assert isinstance(got, jt.NotJudged) and f"no pound rate on {LAST}" in got.why

    def broken(*_: object) -> None:
        raise ValueError("a grid of another shape")

    monkeypatch.setattr(judge_costs, "read", broken)
    with pytest.raises(ValueError, match="another shape"):
        jt.read(HOLDS, door, rates)


def test_the_boards_own_command_prints_both_figures_on_the_strategys_one_row(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """`python -m lab.judge_board <name>` on the planted market: one row a strategy still, the
    dollar edge and what the currency left of it both on it. No rung is asked, none kept proved."""
    door, rates = _planted(0.07)
    monkeypatch.setenv("KESTREL2_DATA", str(tmp_path))
    monkeypatch.setattr(sys, "argv", ["judge_board", HOLDS])
    monkeypatch.setattr(history_bars, "reader", lambda _: door)
    monkeypatch.setattr(history_bars, "pounds", lambda _: rates)
    monkeypatch.setattr(
        judge_kept.Store, "keep", lambda *_: judge_kept.Piece(b"0", judge_kept.Came.GIVEN, "")
    )
    monkeypatch.delitem(sys.modules, "lab.judge_board")
    runpy.run_module("lab.judge_board", run_name="__main__")
    row, holding = capsys.readouterr().out.splitlines()
    assert row.startswith(f"{HOLDS}: ") and row.endswith(jt.read(HOLDS, door, rates).words())
    assert holding.startswith("holding US shares: ")
