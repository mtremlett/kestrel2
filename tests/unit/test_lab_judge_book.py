"""The one daily account book (docs/PLAN.md, PLUMB 3b), against a plain calculation."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction

import numpy as np
import pytest
from numpy.typing import NDArray

from desk.lines import Line
from desk.orders import Leg, charges
from lab import judge_book, worlds

CAPITAL = 1_000_000  #: pence, ten thousand pounds
HAND = judge_book.Costs(5, 100, 5)  #: the costs every sum below was worked at by hand


@dataclass(frozen=True)
class Hard:
    """The hard days: each line's rate, the days its market sat, and its splits."""

    rates: NDArray[np.int64]
    open: NDArray[np.bool_]
    splits: NDArray[np.int64]


def _hard(seed: int, closes: NDArray[np.int64]) -> tuple[NDArray[np.int64], Hard]:
    """Lines 5-9 in dollars at a drifting rate, a bank holiday for all and a wander of their own,
    and a two-for-one split of line 2 on day 100 (its price halved from then)."""
    rng = np.random.default_rng(seed)
    days, lines = closes.shape
    rates = np.full(closes.shape, 1_000_000, dtype=np.int64)
    rates[:, 5:] = 790_000 + rng.integers(-20_000, 20_000, (days, 5))
    sat = np.ones(closes.shape, dtype=np.bool_)
    sat[rng.integers(1, days, 12)] = False
    sat[:, 5:] &= rng.random((days, 5)) > 0.02
    splits = np.ones(closes.shape, dtype=np.int64)
    splits[100:101, 2], sat[100, 2] = 2, True
    closes = closes.copy()
    closes[100:, 2] //= 2
    return closes, Hard(rates, sat, splits)


def _market(seed: int) -> tuple[NDArray[np.int64], NDArray[np.int64]]:
    """Seeded prices in pence from a planted world, and seeded holdings, at most 90% invested."""
    world = worlds.make(seed, worlds.Plant(edge=0.5 if seed % 2 else None))
    closes = np.maximum(1, np.round(10_000 * np.exp(np.cumsum(world.returns.T, axis=0)))).astype(
        np.int64
    )
    held = np.random.default_rng(seed).integers(0, 2, closes.shape) * 900
    return closes, held.astype(np.int64)


def _plain(
    closes: NDArray[np.int64],
    held: NDArray[np.int64],
    hard: Hard | None = None,
    opens: NDArray[np.int64] | None = None,
) -> list[int]:
    """The account worked by hand: shares as dictionaries, money as exact fractions of a pound; a
    unit's pounds each day at that day's rate, a shut market's last close, a split's new shares; a
    line is traded when what it is asked changed since it last could be, or it is 5 points of the
    account, or a quarter of what it is asked, away from it. With `opens` a line that sat trades at
    its open, or its close where it has none, and the day still ends at the closes."""
    shares: dict[int, int] = {}
    asked: dict[int, Fraction | int] = {}
    cash = Fraction(CAPITAL)
    seen: dict[int, int] = {}
    out: list[int] = []
    for day in range(len(closes)):
        for i in range(closes.shape[1]):
            if hard is None or hard.open[day][i]:
                seen[i] = int(closes[day][i])
            shares[i] = shares.get(i, 0) * (1 if hard is None else int(hard.splits[day][i]))
        rate = {i: 1_000_000 if hard is None else int(hard.rates[day][i]) for i in seen}
        end = {i: seen[i] * rate[i] // 1_000_000 for i in seen}
        px = dict(end)
        for i in end:
            if opens is not None and opens[day][i] and (hard is None or hard.open[day][i]):
                px[i] = int(opens[day][i]) * rate[i] // 1_000_000
        worth = cash + sum(n * px.get(i, 0) for i, n in shares.items())
        for i in px:
            shut = hard is not None and not hard.open[day][i]
            ask = Fraction(int(held[day][i]), 10_000) if px[i] else Fraction(0)
            away = abs(Fraction(shares[i] * px[i]) / worth - ask)
            same = asked.get(i, 0) == ask and away <= min(Fraction(5, 100), ask / 4) and px[i]
            want = shares[i] if shut or same else (int(worth * ask / px[i]) if px[i] else 0)
            asked[i] = asked.get(i, 0) if shut else ask
            move = (want - shares[i]) * px[i]
            if move:
                size = abs(Decimal(move))
                fee = max(Decimal(100), (size * 5 / 10_000).quantize(1, ROUND_HALF_UP))
                fee += (size * 5 / 10_000).quantize(1, ROUND_HALF_UP)
                cash -= move + int(fee)
            shares[i] = want
        out.append(int(cash + sum(n * end.get(i, 0) for i, n in shares.items())))
    return out


def test_the_one_daily_book_agrees_to_the_penny_with_a_separate_calculation() -> None:
    """PF22: one book for every rung, equal to the penny on every day of 20 seeded markets; a cost
    left out on purpose (the spread) is caught by the penny."""
    for seed in range(20):
        closes, held = _market(seed)
        book = judge_book.run(closes, held, CAPITAL, HAND)
        assert list(book.equity) == _plain(closes, held), seed
        assert len(book.returns) == len(closes)
    spreadless = judge_book.run(closes, held, CAPITAL, judge_book.Costs(5, 100, 0))
    assert list(spreadless.equity) != _plain(closes, held)


def test_a_fall_before_the_sale_shows_on_its_days_never_on_the_day_of_sale() -> None:
    """PF23: a fall shows on its own days, and the sale day meets only costs."""
    closes = np.array([[100], [100], [50], [50], [50]], dtype=np.int64) * 100
    held = np.array([[9000], [9000], [9000], [0], [0]], dtype=np.int64)
    book = judge_book.run(closes, held, CAPITAL, HAND)
    assert book.returns[2] < -0.4 and abs(book.returns[3]) < 0.001


def test_a_day_cannot_hold_more_than_the_account_nor_lose_over_all_of_it() -> None:
    """PF24: lines each given the whole capital are refused; no day loses over 100%."""
    closes = np.full((3, 2), 10_000, dtype=np.int64)
    with pytest.raises(ValueError, match="basis points"):
        judge_book.run(closes, np.full((3, 2), 10_000, dtype=np.int64), CAPITAL, HAND)
    closes[1:] = 1  #: both lines collapse to a penny
    held = np.full((3, 2), 4_500, dtype=np.int64)
    assert (judge_book.run(closes, held, CAPITAL, HAND).returns > -1).all()


def test_an_account_fully_invested_keeps_back_what_its_trades_cost_on_any_day() -> None:
    """All of the account in one line, then in another, every market open: the money for the costs
    is kept back, never over-invested, whatever the price; with no costs all of it is held."""
    held = np.array([[0, 0], [10_000, 0], [0, 10_000], [0, 10_000], [5_001, 4_999]], dtype=np.int64)
    for price in (10_000, 100, 7):
        flat = np.full(held.shape, price, dtype=np.int64)
        book = judge_book.run(flat, held, CAPITAL, HAND)
        assert CAPITAL * 0.99 < book.equity[-1] < CAPITAL, price
        risen = flat.copy()
        risen[2:] *= 2  #: the first line doubles on the day it is sold, the second as it is bought
        kept = judge_book.run(risen, held, CAPITAL, HAND).equity
        assert 1.98 * CAPITAL < kept[-1] < 2 * CAPITAL, price
        assert judge_book.run(flat, held, CAPITAL, judge_book.Costs(0, 0, 0)).equity == (
            (CAPITAL,) * len(held)
        )


def _book(
    closes: NDArray[np.int64],
    held: NDArray[np.int64],
    hard: Hard | None = None,
    how: judge_book.How | None = None,
) -> judge_book.Book:
    """The book of the holdings, on the hard days if given, traded as `how` says."""
    rates, sat, splits = (hard.rates, hard.open, hard.splits) if hard else (None, None, None)
    return judge_book.run(closes, held, CAPITAL, HAND, rates, sat, splits, how)


def test_the_book_is_right_across_currencies_holidays_splits_deaths_and_copies() -> None:
    """PF25 a holiday keeps its close and its holding, the sale waits for the next sitting; PF26 a
    day with no rate is named; PF27 dollars are pounds at the day's rate before any cost; PF28 a
    split day is charged on the trade, never the extra shares; PF29 a line that dies has its loss in
    the book, 20 of 20; ten copies read within 1% of one line, and a gain paid before the holding
    began earns no more than none."""
    for seed in range(20):
        closes, held = _market(seed)
        closes, hard = _hard(seed, closes)
        assert list(_book(closes, held, hard).equity) == _plain(closes, held, hard), seed
        dies = closes.copy()
        dies[200:, 3] = 0
        alone = np.zeros(closes.shape, dtype=np.int64)
        alone[:, 3] = 4_500
        dead = _book(dies, alone).equity
        assert dead[-1] < 0.6 * dead[199], seed
        asks = np.ones((300, 10), dtype=np.bool_)
        taken = judge_book.take(asks, 1)  #: ten copies ask for one place: the first is taken
        assert (taken[:, 0] == 9_000).all() and int(taken.sum()) == 300 * 9_000
        big, cheap, line = 1_000 * CAPITAL, judge_book.Costs(0, 0, 5), closes[:300, :1]
        one = judge_book.run(line, taken[:, :1], big, cheap)
        ten = judge_book.run(line.repeat(10, axis=1), judge_book.take(asks, 10), big, cheap)
        assert abs(ten.equity[-1] / one.equity[-1] - 1) < 0.01, seed
        late = np.zeros(closes.shape, dtype=np.int64)
        late[1:] = np.where(np.diff(closes, axis=0) > 0, 900, 0)
        assert _book(closes, late).returns.mean() <= 0, seed
    flat = np.full((3, 2), 10_000, dtype=np.int64)
    split = np.array([[1, 1], [2, 1], [1, 1]], dtype=np.int64)
    halved = flat.copy()
    halved[1:, 0] = 5_000
    held = np.full((3, 2), 4_000, dtype=np.int64)
    rates = np.full((3, 2), 1_000_000, dtype=np.int64)
    sat = np.ones((3, 2), dtype=np.bool_)
    rotate = np.array([[9_000, 0], [0, 9_000], [0, 9_000]], dtype=np.int64)
    shut = np.array([[True, True], [False, True], [True, True]])  #: A's market shut as B is bought
    ones = np.full((3, 2), 1_000_000, dtype=np.int64)
    whole = ones // 1_000_000
    for price in (10_000, 100, 7):  #: at a fine price no rounding is left to pay the costs
        book = judge_book.run(flat // 10_000 * price, rotate, CAPITAL, HAND, ones, shut, whole)
        assert book.equity[2] > 0.99 * CAPITAL and book.equity[1] < book.equity[0], price
    free = judge_book.Costs(0, 0, 0)  #: a split is no trade: only a charge on its shares would show
    assert judge_book.run(halved, held, CAPITAL, free, rates, sat, split).equity == (CAPITAL,) * 3
    rates[1, 1] = 0
    with pytest.raises(ValueError, match=r"day 1 has no pound rate for lines \[1\]"):
        _book(flat, held, Hard(rates, sat, np.ones((3, 2), dtype=np.int64)))


def _one(prices: list[int], asks: list[int], costs: judge_book.Costs) -> judge_book.Book:
    """One line's book, its prices in pence and what the rule asks of it each day."""
    closes, held = (np.array(row, dtype=np.int64)[:, None] for row in (prices, asks))
    return judge_book.run(closes, held, CAPITAL, costs)


def test_a_small_drift_is_never_traded_and_one_past_the_band_is_trimmed_once() -> None:
    """Half of 10,000 pounds in a line at 100p is 5,000 shares, a fee of 5 pounds. At 120p it is
    6,000 of 10,995 pounds, 54.6%: kept, free. At 125p it is 6,250 of 11,245, 55.6%: trimmed to
    4,498 shares, 627.50 pounds sold for a fee of 1.32 (a floor of 1, and 32p of spread); then
    kept. Downwards alike: at 80p 4,000 of 8,995 is 44.5%, bought back to 5,621 shares."""
    book = _one([100, 120, 120, 125, 125, 125], [5_000] * 6, HAND)
    assert [h[0] for h in book.held] == [5_000, 5_000, 5_000, 4_498, 4_498, 4_498]
    assert book.equity == (999_500, 1_099_500, 1_099_500, *(1_124_500 - 131,) * 3)
    fell = _one([100, 90, 80, 80], [5_000] * 4, HAND)
    assert [h[0] for h in fell.held] == [5_000, 5_000, 5_621, 5_621]
    #: a tenth-size line's band is a quarter of its ask, 2.5 points: 12.3% is kept, 12.6% is not
    small = _one([100, 126, 130], [1_000] * 3, HAND)
    assert [h[0] for h in small.held] == [1_000, 1_000, 792]


def test_a_rule_that_changes_its_ask_trades_at_once_and_leaves_the_other_lines_alone() -> None:
    """One point more is bought the same day, however small; the line beside it, drifted inside its
    band, pays nothing; a line shut on the day of the change trades when it next sits."""
    closes = np.array([[100, 100], [100, 104], [100, 104], [100, 104]], dtype=np.int64)
    held = np.array([[4_000, 4_000], [4_100, 4_000], [4_100, 4_000], [0, 4_000]], dtype=np.int64)
    free = judge_book.Costs(0, 0, 0)
    book = judge_book.run(closes, held, CAPITAL, free)
    #: worth 10,160 pounds on the second day: 41% of it is 4,165 shares
    assert book.held == ((4_000, 4_000), (4_165, 4_000), (4_165, 4_000), (0, 4_000))
    sat = np.array([[True, True], [False, True], [True, True], [True, True]])
    late = judge_book.run(closes, held, CAPITAL, free, open_=sat)
    assert late.held == ((4_000, 4_000), (4_000, 4_000), (4_165, 4_000), (0, 4_000))


def test_simply_holding_is_banded_as_any_strategy_in_dollars_and_in_pounds() -> None:
    """All of it in one line pays for one purchase and never again; nine tenths of it, the planted
    ride, is trimmed only past 95%. The same prices in dollars at a flat rate trade on the same
    days, and a move of the rate alone is drift like any other."""
    rising = [100, 110, 150, 200, 260, 90]
    whole = _one(rising, [10_000] * 6, HAND)
    assert len({h[0] for h in whole.held}) == 1
    ride = _one(rising, [9_000] * 6, HAND)
    #: 90% at 100p is 94.7% at 200p and 95.9% at 260p, back to 90%, and at 90p 75.7%
    assert [a != b for a, b in zip(ride.held, ride.held[1:], strict=False)] == [
        *(False,) * 3,
        *(True,) * 2,
    ]
    closes = np.array(rising, dtype=np.int64)[:, None] * 100
    asks = np.full(closes.shape, 9_000, dtype=np.int64)
    flat = np.full(closes.shape, 500_000, dtype=np.int64)
    dollars = judge_book.run(closes, asks, CAPITAL, HAND, flat)
    pounds = judge_book.run(closes // 2, asks, CAPITAL, HAND)
    assert dollars.held == pounds.held and dollars.equity == pounds.equity
    moved = judge_book.run(closes * 0 + 100, asks, CAPITAL, HAND, closes * 100)
    assert moved.held == judge_book.run(closes // 100, asks, CAPITAL, HAND).held


def test_drift_alone_never_takes_a_line_past_its_band_nor_the_account_past_the_whole() -> None:
    """On 20 seeded markets, asks that never change: after each close no line is over its ask by
    more than its band, the lines never add to more than the account, and a change that the grown
    lines leave no money for is still paid for in full, by trimming them."""
    for seed in range(20):
        closes = _market(seed)[0]
        for ask in (900, 1_000):
            book = _book(closes, np.full(closes.shape, ask, dtype=np.int64))
            part = np.array(book.held) * closes / np.array(book.equity)[:, None]
            assert part.max() <= ask / 10_000 * 1.25 + 1e-3, seed
            assert part.sum(axis=1).max() <= 1, seed
    closes = np.array([[100, 100], [118, 100]], dtype=np.int64)
    held = np.array([[5_000, 0], [5_000, 5_000]], dtype=np.int64)
    book = judge_book.run(closes, held, CAPITAL, judge_book.Costs(0, 0, 0))
    assert book.held[1] == (4_618, 5_450)  #: half of 10,900 pounds each


def _priced(
    opens: list[int], closes: list[int], asks: list[int], fixed: bool = False
) -> judge_book.Book:
    """One line's book without costs, traded at its opens and marked at its closes."""
    grids = (np.array(row, dtype=np.int64)[:, None] for row in (opens, closes, asks))
    fills, ends, held = grids
    how = judge_book.How(fills, fixed)
    return judge_book.run(ends, held, CAPITAL, judge_book.Costs(0, 0, 0), how=how)


def test_a_decision_made_at_a_close_trades_at_the_next_open_and_the_day_ends_at_its_close() -> None:
    """Half of 10,000 pounds bought at an open of 80p is 6,250 shares, worth 100p each at that
    day's close, sold at the next open of 90p; a day with no open trades at its close. On 20
    seeded markets, on easy and hard days, the book is the separate calculation's to the penny."""
    book = _priced([100, 80, 90, 95], [100, 100, 120, 70], [0, 5_000, 0, 0])
    assert book.held == ((0,), (6_250,), (0,), (0,))
    assert book.equity == (1_000_000, 1_125_000, 1_062_500, 1_062_500)
    none = _priced([0, 0, 90, 95], [100, 100, 120, 70], [0, 5_000, 0, 0])
    assert none.held[1] == (5_000,) and none.equity[2] == 950_000
    for seed in range(20):
        closes, held = _market(seed)
        rng = np.random.default_rng(1_000 + seed)
        opens = (closes * rng.uniform(0.97, 1.03, closes.shape)).astype(np.int64)
        opens[rng.random(closes.shape) < 0.01] = 0
        for hard in (None, _hard(seed, closes)):
            ends, days = (closes, None) if hard is None else hard
            got = _book(ends, held, days, judge_book.How(opens))
            assert list(got.equity) == _plain(ends, held, days, opens), seed


def test_a_fill_at_the_open_sees_no_later_price_and_one_at_the_close_changes_nothing() -> None:
    """Later prices, that same day's close among them, move no holding; fills that are the closes
    give the book that says nothing of fills, on hard days too; `days` cuts the fills alike."""
    closes, held = _market(3)
    opens = closes + 1
    later, how = closes.copy(), judge_book.How(opens)
    later[150:] *= 3
    first, second = (judge_book.run(c, held, CAPITAL, HAND, how=how) for c in (closes, later))
    assert first.held[:151] == second.held[:151] and first.equity[:150] == second.equity[:150]
    ends, hard = _hard(3, closes)
    said, today = _book(ends, held, hard, judge_book.How(ends)), _book(ends, held, hard)
    assert (said.equity, said.held) == (today.equity, today.held)
    part = slice(0, 100)
    cut = judge_book.run(closes[part], held[part], CAPITAL, HAND, how=how.days(part))
    assert cut.equity == first.equity[:100]
    with pytest.raises(ValueError, match="one grid"):
        judge_book.run(closes, held, CAPITAL, HAND, how=how.days(part))


def test_a_fixed_sum_is_the_same_money_each_trade_and_never_touched_between() -> None:
    """Half of the starting 10,000 pounds each trade: 5,000 shares at 100p, left alone as they
    treble (the banded book trims), and again 5,000 pounds, not half of the grown account; when too
    little is left for the whole sum it buys what the money pays for, and a line held is not cut
    to pay for another."""
    prices, asks = [100, 200, 300, 100, 100], [5_000, 5_000, 0, 5_000, 5_000]
    fixed = _priced(prices, prices, asks, fixed=True)
    assert [h[0] for h in fixed.held] == [5_000, 5_000, 0, 5_000, 5_000]
    assert [h[0] for h in _priced(prices, prices, asks).held] == [5_000, 3_750, 0, 9_375, 9_375]
    poor = _priced([100, 50, 100, 100], [100, 50, 100, 100], [10_000, 0, 10_000, 10_000], True)
    assert [h[0] for h in poor.held] == [10_000, 0, 4_999, 4_999]  #: a penny kept back
    closes = np.array([[100, 100], [50, 100], [50, 100]], dtype=np.int64)
    held = np.array([[5_000, 0], [5_000, 5_000], [5_000, 5_000]], dtype=np.int64)
    held[1:, 1] = 5_000
    paid = judge_book.run(closes, held, CAPITAL, HAND, how=judge_book.How(None, True))
    assert paid.held[1][0] == 5_000 and 4_900 < paid.held[1][1] < 5_000


def test_a_trade_is_never_cheaper_in_the_ladders_book_than_on_the_desk() -> None:
    """One cost table: 10,000 pounds of a London fund bought and sold is 55.02 pounds on the desk;
    the ladder's book reads the same table, its parts rounded up, so 56.00, never the 20.00 it was.
    At every size it is no cheaper than the desk but for a rounded penny a leg, and at most three
    parts in a hundred dearer."""
    line, costs = Line("L", "LSE", "GBP", 1), judge_book.Costs()
    for pounds in (50, 500, 1_950, 2_444, 10_000, 250_000):
        legs = [
            charges(line, leg, 1, Decimal(pounds), Decimal(1)).published().total * 100
            for leg in (Leg.BUY, Leg.SALE)
        ]
        ours = 2 * costs.of(pounds * 100)
        assert sum(legs) - 2 <= ours <= sum(legs) * Decimal("1.03") + 2, pounds
        if pounds == 10_000:
            assert (sum(legs), ours) == (5_502, 5_600)


def _stopped(
    opens: list[int], lows: list[int], closes: list[int], asks: list[int], stops: list[int]
) -> judge_book.Book:
    """One line's book in fixed sums without costs, a stop resting at a level each day."""
    fills, low, ends, held, stop = (
        np.array(row, dtype=np.int64)[:, None] for row in (opens, lows, closes, asks, stops)
    )
    how = judge_book.How(fills, True, stop, low)
    return judge_book.run(ends, held, CAPITAL, judge_book.Costs(0, 0, 0), how=how)


def test_a_resting_stop_is_sold_at_it_or_at_a_lower_open_and_an_open_under_it_buys_nothing() -> (
    None
):
    """5,000 shares bought at 100p with a stop at 90p. A low of 88p sells them at 90p, the entry
    day included, though the day closes at 95p; an open of 80p sells at 80p; a low of 91p sells
    none. An open at the stop buys nothing. The next day's ask is traded afresh. A stop's sale pays
    its longer slip, and a level without the days' lows is refused."""
    asks, stops = [5_000, 5_000, 0], [90, 90, 0]
    later = _stopped([100, 100, 95], [91, 88, 95], [100, 95, 95], asks, stops)
    assert [h[0] for h in later.held] == [5_000, 0, 0]
    assert later.equity == (1_000_000, 950_000, 950_000)
    entry = _stopped([100, 95, 95], [89, 95, 95], [95, 95, 95], [5_000, 0, 5_000], [90, 0, 0])
    assert [h[0] for h in entry.held] == [0, 0, 5_263] and entry.equity[0] == 950_000
    gap = _stopped([100, 80, 85], [95, 78, 85], [100, 85, 85], asks, stops)
    assert gap.equity == (1_000_000, 900_000, 900_000) and gap.held[1] == (0,)
    none = _stopped([90, 100, 100], [85, 100, 100], [99, 100, 100], [5_000, 0, 0], [90, 0, 0])
    assert none.held == ((0,),) * 3 and none.equity == (CAPITAL,) * 3
    again = _stopped([100, 100, 100], [89, 100, 100], [100, 100, 100], [5_000] * 3, [90, 0, 0])
    assert [h[0] for h in again.held] == [0, 5_000, 5_000]
    #: 10,000 pounds sold at a stop: the desk's half spread and three times its slip, 44 points
    assert HAND.stopped(1_000_000) - HAND.of(1_000_000) == 500
    line = Line("L", "LSE", "GBP", 1)
    desk = charges(line, Leg.STOP, 1, Decimal(10_000), Decimal(1)).published().total * 100
    assert desk <= judge_book.Costs().stopped(1_000_000) <= desk + 50
    with pytest.raises(ValueError, match="stops need"):
        flat = np.full((3, 1), 100, dtype=np.int64)
        judge_book.run(flat, flat, CAPITAL, HAND, how=judge_book.How(stops=flat))


@pytest.mark.parametrize(
    ("fills", "lows", "said"),
    [
        (None, [100, 85, 100], "stops need the day's own fills"),
        ([100, 0, 100], [100, 85, 100], r"day 1 .* lines \[0\]"),
        ([100, 100, 100], [100, 0, 100], r"day 1 .* lines \[0\]"),
    ],
)
def test_a_stop_is_never_met_by_a_low_from_before_the_line_was_bought(
    fills: list[int] | None, lows: list[int], said: str
) -> None:
    """Asked at the second close, 100, on a day whose low was 85: bought at 100 and sold at its stop
    of 90 the same day, it would have lost a tenth to a low it never saw. A stop rests from an open,
    and a day without an open or a low is no day to rest one."""

    def grid(row: list[int]) -> NDArray[np.int64]:
        return np.array(row, dtype=np.int64)[:, None]

    how = judge_book.How(
        fills=None if fills is None else grid(fills), stops=grid([0, 90, 90]), lows=grid(lows)
    )
    with pytest.raises(ValueError, match=said):
        judge_book.run(grid([100] * 3), grid([0, 5_000, 5_000]), CAPITAL, HAND, how=how)
