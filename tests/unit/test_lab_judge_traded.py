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
from lab import history_bars, judge_basket, judge_costs, judge_kept, universe
from lab import judge_board as jb
from lab import judge_traded as jt
from lab.judge_book import FULL, Costs
from lab.judge_strategies import KINDS

FIRST, LAST = date(2016, 1, 4), date(2026, 11, 13)
LISTED = date(2017, 2, 1)  #: London begins once the US funds have the year the rule looks back on
HOLDS = "dual momentum"  #: holds US shares alone while they beat cash and developed shares
WHOLE = [FULL] + [0] * (KINDS - 1)  #: all of the account in US shares
AFTER, EURO = date(2024, 6, 3), date(2025, 6, 3)  #: two days since SMEA came back to pounds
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
    `fall` a year against the pound; each London line is its US fund's worth, in its currency.
    The four lines XMWX is held as are its fund's worth too, but grow `apart` a year more."""
    rates = {
        d: Decimal(str(round(0.8 * (1 - fall) ** _years(d), 8)))
        for d in (FIRST + timedelta(n) for n in range((LAST - FIRST).days + 1))
    }
    held: dict[str, list[Bar]] = {}
    young = {line.symbol for line in universe.BASKET}
    for kind, us in enumerate(jb.funds()):
        yearly = 1.06 if kind < rising else 1.0
        days = sessions("US", FIRST, LAST)
        held[us.symbol + TAG] = _bars(days, [100 * yearly ** _years(d) for d in days])
        for london in (jt.london()[kind], *(universe.BASKET if kind == 1 else ())):
            days = sessions("LSE", (begins or {}).get(london.symbol, LISTED), LAST)
            pounds = [float(rates[d]) if london.currency == "GBP" else 1.0 for d in days]
            by = yearly + (apart if london.symbol in young else 0.0)
            worth = [100 * by ** _years(d) * r for d, r in zip(days, pounds, strict=True)]
            held[london.symbol] = _bars(days, worth)
            if london.symbol == "SMEA":
                held["SMEA"] = [_times(b, 0.01) for b in _bars(days, [w / 2 for w in worth])]
    return _door(held), rates


def _times(bar: Bar, by: float) -> Bar:
    """SMEA's bar as the archive gives it: `by` of its price up to the recorded day."""
    if bar.day > judge_basket.HUNDREDTH_TO:
        return bar
    return Bar(bar.day, *(bar.close * Decimal(str(by)),) * 4, bar.volume)


def _scaled(bar: Bar, by: str) -> Bar:
    """The bar at `by` times its price."""
    return Bar(bar.day, *(bar.close * Decimal(by),) * 4, bar.volume)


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
    whole, rates = _planted(0.0, {"SJPA": late}, rising=2)

    def without(line: Line) -> Sequence[Bar]:
        if line.symbol == "SJPA":
            raise ValueError("SJPA: no bar held")
        return whole(line)

    short = f"SJPA holds {len(sessions('LSE', late, LAST))} sessions from {late}"
    for door, why in ((whole, short), (without, "SJPA: no bar held")):
        got = jt.read("ten-month average", door, rates)  #: it holds both that rise
        assert isinstance(got, jt.NotJudged)
        assert "in pounds NOT JUDGED" in got.words() and why in got.words()
        with pytest.raises(ValueError, match="ten-month average: no paper ticket.*NOT JUDGED"):
            jt.bought("ten-month average", WHOLE, door, rates)
        assert isinstance(jt.read(HOLDS, door, rates), jt.Traded)  #: US shares alone


def test_a_young_line_is_held_as_its_basket_only_inside_the_tolerance() -> None:
    """XMWX begun in 2023: the kind is held as the four older lines, over the whole window, and the
    row says so. A basket that grows 3% a year faster than XMWX is refused with that figure."""
    late, name = date(2023, 1, 3), "ten-month average"
    got = jt.read(name, *_planted(0.05, {"XMWX": late}, rising=2))
    assert isinstance(got, jt.Traded) and got.first == LISTED
    assert got.notes[-1] == (
        "XMWX held as SMEA+SJPA+CCAU+CPJ1 at November 2026's weights, +0.00% a year from it"
    )
    far = jt.read(name, *_planted(0.05, {"XMWX": late}, rising=2, apart=0.03))
    assert isinstance(far, jt.NotJudged)
    assert "may not stand for XMWX" in far.why and "+2.8" in far.why and "at most 1%" in far.why


def test_smea_is_put_right_by_its_recorded_units_and_no_other_line_is() -> None:
    """The archive's own closes: a hundredth of its pounds, then euros, then pounds. The first are
    put right, the euros left out, the last kept."""
    raw = {
        date(2011, 8, 4): 14.9,  #: before the record begins, in any unit: never read
        date(2023, 11, 24): 0.60075,
        date(2023, 11, 27): 68.8472,
        date(2024, 4, 24): 74.0,
        date(2024, 4, 25): 63.5,
        date(2025, 10, 24): 95.0,
        date(2026, 11, 12): 90.42,
        date(2026, 11, 13): 90.29,
    }
    bars = _bars(list(raw), list(raw.values()))
    smea, sjpa = universe.BASKET[:2]
    assert [(str(b.day), float(b.close)) for b in judge_basket.put_right(smea, bars)] == [
        ("2023-11-24", 60.075),
        ("2024-04-25", 63.5),
        ("2026-11-12", 90.42),
        ("2026-11-13", 90.29),
    ]
    assert [float(b.close) for b in bars] == list(raw.values())  #: the raw ones untouched
    assert judge_basket.put_right(sjpa, bars) is bars


def test_a_restated_smea_is_refused_by_its_units_though_xmwx_is_too_young_to_show_it() -> None:
    """The archive gives SMEA in pounds throughout one day, or for one old day, or a hundredth
    again since, or a new day in euros. XMWX begins on its real first day, August 2024, so the
    tolerance cannot see the old closes: each is refused by SMEA's units, naming the first day."""
    name, smea = "ten-month average", universe.BASKET[0]
    door, rates = _planted(0.0, {"XMWX": date(2024, 8, 27)}, rising=2)
    assert isinstance(jt.read(name, door, rates), jt.Traded)
    given = list(door(smea))
    old = date(2020, 6, 1)
    cases = {
        "whole": ([_times(b, 100) for b in given], given[0].day),
        "one old day": ([_times(b, 100) if b.day == old else b for b in given], old),
        "a hundredth since": ([_scaled(b, "0.01") if b.day >= AFTER else b for b in given], AFTER),
        "a new euro day": ([_scaled(b, "1.17") if b.day == EURO else b for b in given], EURO),
    }
    for case, (bars, first) in cases.items():
        got = jt.read(name, _changed(door, "SMEA", bars), rates)
        assert isinstance(got, jt.NotJudged) and "SMEA" in got.why, case
        assert str(first) in got.why and "XMWX" not in got.why, (case, got.why)
        with pytest.raises(ValueError, match="no paper ticket"):
            jt.bought(name, WHOLE, _changed(door, "SMEA", bars), rates)


def test_a_basket_line_with_no_price_on_its_first_day_is_a_named_lack() -> None:
    """Never a later price read early: the last close at or before the day, else a lack."""
    days = [date(2025, 4, 1), date(2025, 4, 2)]
    flat = dict.fromkeys(days, Decimal(1))
    before = {date(2025, 3, 31): Decimal(1), days[1]: Decimal(9)}  #: shut on the first day
    parts = judge_basket.parts([before, flat, flat, flat], days)
    assert parts[0, 0] == pytest.approx(judge_basket.WEIGHTS[0] / sum(judge_basket.WEIGHTS))
    assert parts[1, 0] > parts[0, 0]
    with pytest.raises(judge_basket.Lacks, match="no price yet"):
        judge_basket.parts([{days[1]: Decimal(9)}, flat, flat, flat], days)


def test_a_basket_is_kept_as_shares_between_resets_and_a_ticket_buys_its_four_lines(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Europe doubles in one April night and the rest stand still: it is left at its larger part
    until June's first session, then put back to its weight. A ticket buys the four at theirs."""
    days = [date(2025, 4, 1), date(2025, 4, 2), date(2025, 5, 30), date(2025, 6, 2)]
    flat = dict.fromkeys(days, Decimal(1))
    up = dict(zip(days, map(Decimal, (1, 2, 2, 2)), strict=True))
    weight = [w / sum(judge_basket.WEIGHTS) for w in judge_basket.WEIGHTS]
    parts = judge_basket.parts([up, flat, flat, flat], days)
    grown = 2 * weight[0] / (1 + weight[0])
    assert parts[:, 0].tolist() == pytest.approx([weight[0], grown, grown, weight[0]])
    assert parts.sum(axis=1).tolist() == pytest.approx([1.0] * 4)
    worth = judge_basket.worth([up, flat, flat, flat])
    assert float(worth[days[1]] / worth[days[0]]) == pytest.approx(1 + weight[0])

    door, rates = _planted(0.0, rising=2)
    asks = [0, FULL // 9] + [0] * (KINDS - 2)
    with pytest.raises(ValueError, match="no paper ticket, no ISA page seen for SJPA, CCAU"):
        jt.bought("ten-month average", asks, door, rates)
    monkeypatch.setattr(judge_basket, "ISA_UNCONFIRMED", frozenset())
    buys = jt.bought("ten-month average", asks, door, rates)
    assert [line.symbol for line, _, _ in buys] == ["SMEA", "SJPA", "CCAU", "CPJ1"]
    assert [w for _, _, w in buys] == [int(FULL // 9 * w) for w in weight]


def test_a_line_whose_prices_change_scale_is_not_judged_by_name() -> None:
    """The archive's SMEA stands at a hundredth of its price up to November 2023: such a jump is
    never read as a gain."""
    door, rates = _planted(0.0)
    turn = date(2023, 11, 27)
    bars = [replace(b, close=b.close / 100) if b.day < turn else b for b in door(jt.london()[0])]
    whole = [replace(b, open=b.close, high=b.close, low=b.close) for b in bars]
    got = jt.read(HOLDS, _changed(door, "VUSA", whole), rates)
    assert isinstance(got, jt.NotJudged) and f"VUSA's prices change scale on {turn}" in got.why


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
    empty = jt.read(HOLDS, _changed(without, "VUSA" + TAG, []), rates)
    assert empty == low  #: a twin held with nothing in it is no twin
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
    assert judge_basket.dollar_days(line, wrong, rates) == tuple(
        clean[n].day for n in (0, 700, len(clean) - 1)
    )
    assert judge_basket.dollar_days(jt.london()[2], wrong, rates) == ()  #: quoted in dollars
    fell = [
        replace(b, close=b.close * Decimal("0.9")) if n > 700 else b for n, b in enumerate(clean)
    ]
    assert judge_basket.dollar_days(line, fell, rates) == ()
    middle = _changed(door, "VUSA", [*clean[:700], wrong[700], *clean[701:]])
    got, true = jt.read(HOLDS, middle, rates), jt.read(HOLDS, door, rates)
    assert isinstance(got, jt.Traded) and isinstance(true, jt.Traded)
    assert got.pounds == pytest.approx(true.pounds, abs=0.0005)
    assert "1 days of VUSA priced in dollars left out" in got.words()


def test_a_day_in_dollars_is_found_when_the_pound_is_weak_too() -> None:
    """At 0.90 pounds a dollar, as in September 2022, a dollar price stands only 11% off."""
    line, days = jt.london()[0], sessions("LSE", date(2022, 9, 1), date(2022, 10, 14))
    closes = [60.0 / 0.9 if day == date(2022, 9, 27) else 60.0 for day in days]
    rates = dict.fromkeys(days, Decimal("0.9"))
    assert judge_basket.dollar_days(line, _bars(days, closes), rates) == (date(2022, 9, 27),)


def test_the_gap_is_split_into_currency_costs_and_tracking_that_add_up_to_it() -> None:
    """A dollar losing 5% a year and a basket that grows 0.8% a year more than its fund: the
    currency and the line's tracking each take their own share, and the three are the whole gap."""
    door, rates = _planted(0.05, rising=2, apart=0.008)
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

    def door(line: Line) -> Sequence[Bar]:  #: London in small shares, so trims are daily
        bars = whole(line)
        if line.venue != "LSE":
            return bars
        by = 20 if line.symbol == "SMEA" else 100  #: SMEA's units are told by its pounds
        return _bars([b.day for b in bars], [float(b.close) / by for b in bars])

    name = "ten-month average"
    got = jt.read(name, door, rates)
    assert isinstance(got, jt.Traded) and 0 < got.doubled < got.pounds < 0.02 and not got.clears
    assert f"doubled costs {got.doubled:.2%}" in got.words()
    with pytest.raises(ValueError, match=f"{name}: no paper ticket"):
        jt.bought(name, WHOLE, door, rates)
    monkeypatch.setattr(jt, "LONDON_COSTS", replace(jt.LONDON_COSTS, minimum=0))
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
    schedule = Costs(commission_bp=9, minimum=187, half_spread_bp=22)
    assert (
        schedule == jt.LONDON_COSTS
    )  #: 0.05% + 0.0045% + 0.03%, up; 1.70 + 0.11 + 0.06; 2 x 0.11%
    assert (got.first, got.last) == (vusa[0].day, vusa[-1].day) == (LISTED, LAST)
    assert got.dollars == close(yearly(vti, 0.0010))  #: the board's 0.05% and 0.05%
    assert got.pounds == close(yearly(vusa, 0.0031))  #: London's 0.09% and 0.22%
    assert got.doubled == close(yearly(vusa, 0.0062)) and got.doubled < got.pounds
    move = float(rates[LAST] / rates[LISTED]) ** (252 / len(vusa)) - 1
    turned = (1 + yearly(vti, 0.0010)) * (1 + move) - 1  #: the US fund in pounds
    assert got.currency == close(turned - yearly(vti, 0.0010))
    assert got.costs == close(yearly(vti, 0.0031) - yearly(vti, 0.0010))
    assert got.tracking == close(yearly(vusa, 0.0031) - (1 + yearly(vti, 0.0031)) * (1 + move) + 1)

    monkeypatch.setattr(jt, "LONDON_COSTS", Costs(0, 0, 0))
    free = jt.read(HOLDS, door, rates)
    assert isinstance(free, jt.Traded)
    assert free.doubled == free.pounds == pytest.approx(yearly(vusa, 0), abs=1e-5)
    gap = (free.currency, free.costs, free.tracking)
    assert sum(gap) == pytest.approx(free.pounds - free.dollars, abs=1e-12)
    assert free.words() == (
        f"2017-02-01 to 2026-11-13, after costs: on the US funds in dollars {got.dollars:.2%} a"
        f" year, on the London lines in pounds {yearly(vusa, 0):.2%} a year (doubled costs"
        f" {yearly(vusa, 0):.2%}); the gap in points: currency {gap[0] * 100:+.2f}, costs"
        f" {gap[1] * 100:+.2f}, tracking {gap[2] * 100:+.2f}; VUSA's dividends not counted;"
        f" priced by {orders.BROKER}"
    )


def test_one_purchase_is_charged_londons_costs_to_the_penny_and_twice_them_doubled() -> None:
    """Half of a million pounds bought at one close, at 1 pound a share or at 1.25 dollars and 0.80
    pounds a dollar: 450 pounds of commission and 1,100 of spread and slippage, no more."""
    day, half = date(2025, 7, 1), np.array([[FULL // 2]], dtype=np.int64)
    for line, price in ((jt.london()[0], 1.0), (jt.london()[2], 1.25)):
        got = jt.in_pounds([line], [_bars([day], [price])], half, {day: Decimal("0.8")})
        assert (got.gain, got.doubled) == (-1_550 * 100 * jt.FINE, -3_100 * 100 * jt.FINE)


def test_both_figures_stop_on_the_last_london_day() -> None:
    """The US funds hold two more years, up a half: the dollar figure does not take them in."""
    door, rates = _planted(0.0)
    end = date(2023, 12, 29)

    def ended(line: Line) -> Sequence[Bar]:
        bars = door(line)
        if line.venue == "LSE":
            return [bar for bar in bars if bar.day <= end]
        up = Decimal("1.5") if line.symbol == "VTI" + TAG else Decimal(1)
        return [replace(b, close=b.close * up) if b.day > end else b for b in bars]

    got = jt.read(HOLDS, ended, rates)
    assert isinstance(got, jt.Traded) and got.last == end
    assert got.dollars == pytest.approx(0.06, abs=0.002)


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
