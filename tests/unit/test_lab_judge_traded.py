"""RB-400: each strategy judged again on the London lines he would hold, in pounds."""

from __future__ import annotations

import itertools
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
from lab import history_bars, judge_costs, judge_kept
from lab import judge_board as jb
from lab import judge_traded as jt
from lab.judge_book import FULL, table
from lab.judge_strategies import KINDS, THE_FOUR, Grid
from lab.search_door import names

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
    fall: float, begins: dict[str, date] | None = None, rising: int = 1
) -> tuple[Door, Rates]:
    """The first `rising` kinds up 6% a year in dollars, the others flat, and a dollar that loses
    `fall` a year against the pound; each London line is its US fund's worth, in its currency."""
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
        worth = [100 * yearly ** _years(d) * r for d, r in zip(days, pounds, strict=True)]
        held[london.symbol] = _bars(days, worth)

    def door(line: Line) -> Sequence[Bar]:
        if line.symbol not in held:
            raise ValueError(f"the store holds no {line.symbol}")
        return held[line.symbol]

    return door, rates


def test_a_dollar_edge_the_currency_eats_is_seen_beside_it_and_gets_no_ticket() -> None:
    """The known answer: 6% a year in dollars while the dollar loses 7% a year is about 1.4% lost
    in pounds; with the dollar still, the same strategy earns nearly its 6% and is let through."""
    door, rates = _planted(fall=0.07)
    eaten = jt.read(HOLDS, door, rates)
    assert isinstance(eaten, jt.Traded)
    assert eaten.dollars == pytest.approx(0.06, abs=0.004)
    assert eaten.pounds == pytest.approx(1.06 * 0.93 - 1, abs=0.004)
    assert eaten.currency == pytest.approx(-0.07, abs=0.002)
    said = eaten.words()
    assert said.index("in dollars") < said.index("in pounds")
    assert f"{eaten.dollars:.2%}" in said and f"{eaten.pounds:.2%}" in said
    assert f"the dollar moved {eaten.currency:.2%}" in said and orders.BROKER in said
    with pytest.raises(ValueError, match=f"{HOLDS}: no paper ticket.*in pounds"):
        jt.bought(HOLDS, WHOLE, door, rates)
    door, rates = _planted(fall=0.0)
    still = jt.read(HOLDS, door, rates)
    assert isinstance(still, jt.Traded)
    assert still.pounds == pytest.approx(still.dollars, abs=0.004)
    vusa = jt.london()[0]
    assert jt.bought(HOLDS, WHOLE, door, rates) == ((vusa, door(vusa)[-1], FULL),)
    eimi = jt.london()[2]  #: quoted in dollars, and handed over so, its line saying it
    halves = [FULL // 2, 0, FULL // 2] + [0] * (KINDS - 3)
    _, (line, bar, weight) = jt.bought(HOLDS, halves, door, rates)
    assert (line, line.currency, bar, weight) == (eimi, "USD", door(eimi)[-1], FULL // 2)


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
    whole, rates = _planted(0.0, {"XMWX": late}, rising=2)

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
    """An account of 10,000 pounds, for a floor of 1.87 weighs nothing on the board's million. Two
    lines sold and bought back about twice a year (a one-day dip in New York turns the rule), each
    trade paying the least commission: at full size the 6% a year outlasts it with every cost
    doubled; at the costs rung's tenth it does not, so no ticket. With no least commission the
    same tenth still gains: that floor alone decides."""
    monkeypatch.setattr("lab.judge.CAPITAL", 1_000_000)
    whole, rates = _planted(0.0, rising=2)
    dips = [fund.symbol + TAG for fund in jb.funds()[:2]]

    def door(line: Line) -> Sequence[Bar]:  #: London in shares of under a pound, never dipping
        bars, small = whole(line), line.venue == "LSE"
        cut = [1 if small or line.symbol not in dips or n % 120 else 1.1 for n in range(len(bars))]
        return [
            replace(b, close=b.close / Decimal(100 if small else str(c)))
            for b, c in zip(bars, cut, strict=True)
        ]

    name = "ten-month average"
    got = jt.read(name, door, rates)
    assert isinstance(got, jt.Traded) and 0 < got.doubled < got.pounds < 0.02 and not got.clears
    assert f"doubled costs {got.doubled:.2%}" in got.words()
    with pytest.raises(ValueError, match=f"{name}: no paper ticket"):
        jt.bought(name, WHOLE, door, rates)
    monkeypatch.setattr(jt, "table", lambda line: (table(line)[0], 0, table(line)[2]))
    free = jt.read(name, door, rates)
    assert isinstance(free, jt.Traded) and free.clears


def test_every_printed_figure_is_the_one_worked_by_hand(monkeypatch: pytest.MonkeyPatch) -> None:
    """US shares bought once on the window's first day and kept to its last: each figure is the last
    close over the first, less what the one purchase cost, made a year. With no costs, doubling
    them changes nothing, so the doubled figure is the pound figure."""
    door, rates = _planted(0.07)
    vusa, vti = door(jt.london()[0]), door(replace(jb.funds()[0], symbol="VTI" + TAG))
    vti = [bar for bar in vti if bar.day >= LISTED]

    def yearly(bars: Sequence[Bar], cost: float) -> float:
        whole = float(bars[-1].close / bars[0].close) * (1 - cost)
        return float(whole ** (252 / len(bars)) - 1)

    def close(figure: float) -> object:
        return pytest.approx(figure, abs=0.0006)  #: a year's share of the daily top-ups' floors

    got = jt.read(HOLDS, door, rates)
    assert isinstance(got, jt.Traded)
    assert table(jt.london()[0]) == (6, 117, 14)  #: 0.05% + 0.0045%, up; 1 + 0.11 + 0.06; 2 x 0.07%
    assert table(jt.london()[2]) == (6, 187, 17)  #: a line in dollars: the 0.03% change as well
    assert (got.first, got.last) == (vusa[0].day, vusa[-1].day) == (LISTED, LAST)
    assert got.dollars == close(yearly(vti, 0.0020))  #: the board's 0.06% and 0.14%
    assert got.pounds == close(yearly(vusa, 0.0020))  #: a pound line's 0.06% and 0.14%
    assert got.doubled == close(yearly(vusa, 0.0040)) and got.doubled < got.pounds
    move = float(rates[LAST] / rates[LISTED]) ** (252 / len(vusa)) - 1
    assert got.currency == pytest.approx(move, abs=1e-12)

    monkeypatch.setattr(jt, "table", lambda _: (0, 0, 0))
    free = jt.read(HOLDS, door, rates)
    assert isinstance(free, jt.Traded)
    assert free.doubled == free.pounds == pytest.approx(yearly(vusa, 0), abs=1e-5)
    assert free.words() == (
        f"2017-02-01 to 2025-12-31, after costs: on the US funds in dollars {got.dollars:.2%} a"
        f" year, on the London lines in pounds {yearly(vusa, 0):.2%} a year (doubled costs"
        f" {yearly(vusa, 0):.2%}, {jt.london()[0].symbol}'s dividends not counted, the dollar moved"
        f" {move:.2%} a year"
        f" against the pound), priced by {orders.BROKER}"
    )


def test_one_purchase_is_charged_londons_costs_to_the_penny_and_twice_them_doubled() -> None:
    """Half of a million pounds bought at one close, at 1 pound a share or at 1.25 dollars and 0.80
    pounds a dollar: 300 pounds of commission and 700 of spread and slippage, no more, and on the
    dollar line alone 150 to change the money."""
    day, half = date(2025, 7, 1), np.array([[FULL // 2]], dtype=np.int64)
    for line, price, paid in ((jt.london()[0], 1.0, 1_000), (jt.london()[2], 1.25, 1_150)):
        got = jt.in_pounds([line], [_bars([day], [price])], half, {day: Decimal("0.8")})
        assert (got.gain, got.doubled) == (-paid * 100 * jt.FINE, -2 * paid * 100 * jt.FINE)


def test_both_figures_stop_on_the_last_london_day() -> None:
    """The US funds hold two more years, up two fifths: the dollar figure does not take them in."""
    door, rates = _planted(0.0)
    end = date(2023, 12, 29)

    def ended(line: Line) -> Sequence[Bar]:
        bars = door(line)
        if line.venue == "LSE":
            return [bar for bar in bars if bar.day <= end]
        up = Decimal("1.4") if line.symbol == "VTI" + TAG else Decimal(1)
        return [replace(b, close=b.close * up) if b.day > end else b for b in bars]

    got = jt.read(HOLDS, ended, rates)
    assert isinstance(got, jt.Traded) and got.last == end
    assert got.dollars == pytest.approx(0.06, abs=0.002)


def test_the_dollar_figure_is_told_at_the_fill_the_board_judged(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A catalogue rule in on every other day, each day it buys opening 2% under a close it then
    regains: at its opens it gains, and at the closes it could only pay costs."""
    door, rates = _planted(0.0)

    def flat(line: Line) -> Sequence[Bar]:
        if line.venue == "LSE":
            return door(line)
        high, lows = Decimal(100), (Decimal(98), Decimal(100))
        return [
            Bar(b.day, low, high, low, high, 0)
            for b, low in zip(door(line), itertools.cycle(lows), strict=False)
        ]

    def plant(_: str, funds: Sequence[Sequence[Bar]]) -> Grid:
        made = np.zeros((len(funds[0]), len(funds)), dtype=np.int64)
        made[1::2, 0] = FULL // 2  #: decided at the close before a day that opens low
        return made

    monkeypatch.setattr("lab.judge_catalogue.decided", plant)
    got = jt.read("donchian_channel_breakout", flat, rates)
    assert isinstance(got, jt.Traded) and got.dollars > 0.5


def test_a_rule_of_the_frozen_list_is_judged_in_pounds_too(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The board takes the frozen list's rules by their own door, with the sessions' days: asked of
    one, the pound figure is that of the same decisions made by another name, never a crash after
    the board has judged it."""
    door, rates = _planted(0.0)
    asked: list[tuple[date, ...]] = []

    def decided(_: str, closes: Grid, days: tuple[date, ...]) -> Grid:
        asked.append(days)
        return THE_FOUR[HOLDS](closes)

    monkeypatch.setattr("lab.search_door.decided", decided)
    name = names()[0]
    assert jt.read(name, door, rates) == jt.read(HOLDS, door, rates)
    assert asked == [tuple(sessions("US", FIRST, LAST))]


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
    monkeypatch.setattr(history_bars, "reader", lambda _, **_sealed: door)
    monkeypatch.setattr(history_bars, "pounds", lambda _: rates)
    monkeypatch.setattr(
        judge_kept.Store, "keep", lambda *_: judge_kept.Piece(b"0", judge_kept.Came.GIVEN, "")
    )
    monkeypatch.delitem(sys.modules, "lab.judge_board")
    runpy.run_module("lab.judge_board", run_name="__main__")
    row, holding = capsys.readouterr().out.splitlines()
    assert row.startswith(f"{HOLDS}: ") and row.endswith(jt.read(HOLDS, door, rates).words())
    assert holding.startswith("holding US shares: ")


def test_a_london_line_kept_with_its_dividends_is_judged_with_them_and_one_without_is_named() -> (
    None
):
    """The pound figure reads a London line's dividend twin when the store keeps one: 3% a year
    paid out lifts a 6% line to about 9%, and no word says its dividends are missing; a line whose
    twin is not kept is judged as traded and named as not counted, never the whole row."""
    planted, rates = _planted(fall=0.0)
    vusa = jt.london()[0]
    paid = {
        vusa.symbol + TAG: [
            replace(bar, close=bar.close * Decimal(str(round(1.03 ** _years(bar.day), 8))))
            for bar in planted(vusa)
        ]
    }

    def door(line: Line, twins: dict[str, list[Bar]]) -> Sequence[Bar]:
        try:
            return twins.get(line.symbol) or planted(line)
        except KeyError:
            raise ValueError(f"the store holds no {line.symbol}") from None

    kept = jt.read(HOLDS, lambda line: door(line, paid), rates)
    assert isinstance(kept, jt.Traded)
    assert kept.pounds == pytest.approx(1.06 * 1.03 - 1, abs=0.004)
    assert "not counted" not in kept.words()
    bare = jt.read(HOLDS, lambda line: door(line, {}), rates)
    assert isinstance(bare, jt.Traded)
    assert bare.pounds == pytest.approx(0.06, abs=0.004)
    assert f"{vusa.symbol}'s dividends not counted" in bare.words()
    stale = {vusa.symbol + TAG: paid[vusa.symbol + TAG][:-5]}
    old = jt.read(HOLDS, lambda line: door(line, stale), rates)
    assert isinstance(old, jt.Traded)
    assert f"{vusa.symbol}'s dividends not counted" in old.words()
