"""The stress scenarios: a strategy's trades replayed through the 2008 crash, the flash
crashes and the 2020 crash, what a black swan's gap would take from it in a night, and an
episode the rule was never shown able to trade through untested."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal

import pytest
from test_lab_holding import test_a_strategy_and_its_market_give_both_figures_and_the_difference
from test_lab_reproduce import AT_CLOSE, _figure
from test_lab_reproduce import _bars as _author
from test_lab_rung import AAPL, POUND, SHAPE, TEN_K, _bars, _charged, _walk, line_of

from desk import orders, orders_parts
from desk.lines import LINES
from desk.orders import Leg
from desk.store import Bar
from lab import market, reproduce, rung, stress
from lab.cell import Cell
from lab.reproduce import Fill
from lab.rung import Answer
from lab.stress import Gap, Stressed

VUSA = next(line for line in LINES if line.symbol == "VUSA")

GFC, MAY, AUGUST, CRASH = (episode.name for episode in stress.EPISODES)
TENTH = Decimal("0.1")


def _flash(late: int = 0) -> tuple[Bar, ...]:
    """A smaller trade in January 2010, so the rule has traded; then SHAPE's around 6 May,
    bar 125: decided on bar 122, bought at bar 123's open of 10.70, stopped at 9.36 within
    bar 125. Or so many days later. Then a quiet week."""
    return _bars([10] * 20 + [10.4, 10.6, 10.6, 9.4, 9.4] + [10] * (77 + late) + SHAPE + [10] * 7)


def _stress(bars: Sequence[Bar], symbol: str = "VUSA", rates: rung.Rates = POUND) -> Stressed:
    window = Cell("breakout_20_10", line_of(symbol), bars[0].day, bars[-1].day)
    return stress.judge(window, bars, TEN_K, rates)


def _early(seed: int) -> tuple[Bar, ...]:
    """A walk of 7,000 days from 1 January 2006: a history that holds the 2008 crash whole."""
    back = date(2010, 1, 1) - date(2006, 1, 1)
    return tuple(replace(bar, day=bar.day - back) for bar in _walk(seed, 0.008, days=7000))


def _rates(bars: Sequence[Bar]) -> dict[date, Decimal]:
    """A rate of its own for every day of a week, from 0.3 to 0.9."""
    return {bar.day: Decimal(n % 7 + 3) / 10 for n, bar in enumerate(bars)}


def _took(symbol: str, shares: int, held: str, opened: str) -> Decimal:
    """What a night's gap takes from shares held at the night's close or their cost, whichever
    is less (open profit is not the capital given): the fall, and the sale at the morning's
    open priced as a stop's, at the desk's own rates."""
    sale = orders.charges(line_of(symbol), Leg.STOP, shares, Decimal(opened), Decimal(1))
    return shares * (Decimal(held) - Decimal(opened)) + sale.total


def _marked(found: Stressed, bars: Sequence[Bar], rates: rung.Rates = POUND) -> None:
    """Each episode tested is the market's rung's own marking of its days, summed in pounds."""
    for replay in (replay for replay in found.episodes if replay.made is not None):
        e, summed = replay.episode, Decimal(0)
        for p in found.verdict.trades:
            days = market.daily([p], bars, found.verdict.key.cell.line, rates)
            summed += sum(p.paid * v for day, v in days.items() if e.first <= day <= e.last)
        assert replay.made is not None and abs(replay.made - summed) < Decimal("1e-18")
        held = [p for p in found.verdict.trades if p.held[0] <= e.last and e.first <= p.held[1]]
        assert list(replay.trades) == held


def test_an_episode_is_replayed_in_pounds_after_costs() -> None:
    assert [(e.name, e.first, e.last) for e in stress.EPISODES] == [
        ("the 2008 crash", date(2007, 10, 10), date(2009, 3, 9)),
        ("the flash crash of May 2010", date(2010, 5, 6), date(2010, 5, 7)),
        ("the flash crash of August 2015", date(2015, 8, 24), date(2015, 8, 24)),
        ("the 2020 crash", date(2020, 2, 20), date(2020, 3, 23)),
    ]
    bars = _flash()
    found = _stress(bars)
    _, trade = found.verdict.trades
    may = found.episodes[1]
    #: 192 shares worth 2,112 at the close before it; the stop brought 1,797.12, less both
    #: legs' costs at the desk's rates: the flash crash took all of the trade's loss and more
    sold = Decimal("1797.12")
    made = sold - 2112 - _charged(Decimal("2054.40"), sold, stopped=True).total
    assert (may.episode.name, may.trades, may.made) == (MAY, (trade,), made)
    assert found.worst == -made / 2_000 and found.verdict.answer is Answer.THIN
    #: a dollar line: each close and each fill at its own day's rate, the dollar's move in it
    _marked(_stress(bars, "AAPL", _rates(bars)), bars, _rates(bars))
    for late in range(-4, 5):  #: bought or sold before it, on its first day, its last, after
        _marked(_stress(_flash(late)), _flash(late))
        assert _stress(_flash(late)).untested == (GFC, AUGUST, CRASH)
    for seed in range(2):  #: a history from 2006: every episode, the 2008 crash first, replayed
        bars = _early(seed)
        found = _stress(bars)
        _marked(found, bars)
        assert found.untested == () and found.verdict.answer is Answer.PASS
        assert any(replay.trades and replay.made for replay in found.episodes), seed
        assert found.episodes[0].trades and found.episodes[0].made, "the 2008 crash, traded"
        assert found.gap is not None and found.worst is not None
        costs = [found.gap.lost, *(-replay.made for replay in found.episodes if replay.made)]
        assert found.worst == max(costs) / 2_000 > 0


def test_an_episode_the_rule_was_not_shown_able_to_trade_through_is_untested() -> None:
    bars = _flash()
    assert _stress(bars).untested == (GFC, AUGUST, CRASH), "bars from 2010 to May: never a pass"
    #: out of the market throughout, having traded before it: tested, and it cost nothing
    aside = _stress(_bars(SHAPE + [10] * 105)).episodes[1]
    assert (aside.trades, aside.made) == ((), Decimal(0))
    #: but a rule that had never bought before it began was not shown able to: a line listed
    #: weeks before, its rule still warming, or one whose first buy is on its first day
    assert _stress(bars[110:]).untested == (GFC, MAY, AUGUST, CRASH)
    first = _stress(_bars([10] * 105 + SHAPE))  #: decided on 6 May, the episode's first day
    assert first.untested == (GFC, MAY, AUGUST, CRASH) and len(first.verdict.trades) == 1
    #: nor is a trade never judged, bought on the last close with no morning to fill it: one
    #: decided before it or within it; but one decided on its last day, 7 May, is bought after it
    for late, untested in ((0, 4), (3, 4), (4, 3)):
        unfilled = _stress(_bars(SHAPE + [10] * (77 + late) + SHAPE[:21]))
        assert len(unfilled.verdict.trades) == 1 and len(unfilled.untested) == untested, late
    #: one still held when the bars end is judged, marked at its last close (his 29 Nov)
    held = _stress(_bars(SHAPE + [10] * 77 + SHAPE[:23] + [11, 11]))
    assert held.verdict.marked == 1 and MAY not in held.untested
    #: nor an episode with a session of its venue the line has no bar for: a fall not seen
    for lost in (125, 126):
        assert _stress(bars[:lost] + bars[lost + 1 :]).untested == (GFC, MAY, AUGUST, CRASH)
    early = _early(0)  #: and a history from 2006 lacking the day Lehman fell is not through 2008
    lehman = [bar for bar in early if bar.day != date(2008, 9, 15)]
    assert _stress(early).untested == () and _stress(lehman).untested == (GFC,)
    #: and its reason says so, whatever the worst tested scenario was: never a silent pass
    assert "untested" not in _stress(early).judged()[1]
    assert _stress(lehman).judged()[1].endswith(f"; untested: {GFC}")
    none = _stress(_bars(SHAPE[:21]))
    assert (none.verdict.answer, none.gap, none.worst) == (Answer.THIN, None, None)
    #: a window that starts after the line's first bar could leave out a trade held into it
    for start in (1, 124):
        cut = Cell("breakout_20_10", VUSA, bars[start].day, bars[-1].day)
        with pytest.raises(ValueError, match="ask of the whole history"):
            stress.judge(cut, bars, TEN_K, POUND)
    with pytest.raises(ValueError, match="no bars in the window"):
        stress.judge(cut, bars[:100], TEN_K, POUND)


def test_the_gap_limit_is_capital_over_holdings_so_a_gap_past_a_lines_share_fails() -> None:
    """His 20% is of the capital a strategy is given: one line's share, capital over holdings
    (a fifth of the account), so a whole position lost in a night is past it, never within."""
    found = _stress(_flash())
    assert Decimal("0.2") == stress.STRESS_LIMIT and found.share == 10_000 / TEN_K.holdings
    assert found.gap is not None
    gap = found.gap

    def lose(pounds: int, lost: int | None = None) -> Stressed:
        crash = replace(found.episodes[3], made=Decimal(-pounds))
        night = None if lost is None else replace(gap, lost=Decimal(lost))
        return replace(found, episodes=(*found.episodes[:3], crash), gap=night)

    assert lose(390).judged()[0] is Answer.PASS and lose(400).judged()[0] is Answer.PASS
    answer, why = lose(410).judged()
    assert answer is Answer.FAIL and why == (
        f"worst: {CRASH} lost 410.00 pounds; the limit is 400.00; untested: {GFC}, {AUGUST}"
    )
    assert lose(410).worst == Decimal("0.205") and lose(-10, 401).judged()[0] is Answer.FAIL
    assert replace(found, episodes=(), gap=None).judged()[0] is Answer.THIN


def test_a_leveraged_lines_gap_loses_its_leverage_times_a_plain_ones(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """At one cost rate a 3x line's gap takes thrice a plain one's share of each pound it holds; the
    desk holds a third of the pounds of it, so in pounds both lose alike, within the limit. With no
    episode tested a gap within the limit is THIN, never a pass (untested is not survived); one past
    it still fails."""
    monkeypatch.setattr(orders_parts, "PLAIN_RATE", orders_parts.HALF_SPREAD)
    monkeypatch.setattr(orders_parts, "READ_COST", {})
    plain, geared = _stress(_flash()), _stress(_flash(), "3LGO")
    assert plain.gap is not None and geared.gap is not None and plain.share == geared.share

    close = Decimal("10.60")  #: the worst night's, January's trade, both lines
    assert (close - geared.gap.open) == 3 * (close - plain.gap.open) == 3 * close * stress.FALL
    assert abs(geared.gap.lost - plain.gap.lost) < plain.gap.lost / 20 < plain.share / 5
    early = _bars([10] * 20 + [10.4, 11, 11.5, 9.4, 9.4])  #: one trade, in early 2010
    for alone in (_stress(early), _stress(early, "3LGO")):
        assert alone.untested == (GFC, MAY, AUGUST, CRASH) and alone.gap is not None
        answer, why = alone.judged()
        assert answer is Answer.THIN and why.startswith("worst: only the gap was tested"), why
        assert replace(alone, gap=replace(alone.gap, lost=Decimal(401))).judged()[0] is Answer.FAIL


def test_the_gap_is_a_black_swans_fall_in_a_night_times_the_leverage_on_the_worst_night() -> None:
    assert TENTH == stress.FALL
    bars = _flash()
    plain = _stress(bars)
    #: held after a close of 10.60, its 192 shares bought at 10.50 for 2,016: the 0.10 of open
    #: profit is not the capital given; it opens a tenth down at 9.54 and they bring 1,831.68,
    #: less a sale that slips as a stop's. May's trade, bought at 10.70 and closed at 11, takes
    #: less: its fall to 9.90 gives 0.30 back above what it cost
    took = _took("VUSA", 192, "10.50", "9.54")
    assert plain.gap == Gap(bars[22].day, Decimal("9.54"), plain.verdict.trades[0], took)
    #: a line of three times opens three tenths down: 63 shares bought for 661.50 open at 7.42
    #: and bring 467.46, less the sale's costs, the spread and the slippage thrice as wide
    geared = _stress(bars, "3LGO")
    thrice = geared.verdict.trades[0]
    assert (thrice.shares, thrice.held) == (63, (bars[21].day, bars[24].day))
    assert geared.gap == Gap(
        bars[22].day, Decimal("7.42"), thrice, _took("3LGO", 63, "10.50", "7.42")
    )
    #: every night it was held and no other, never the night before the buy filled, though that
    #: close of 10.40 is higher; bought at 10.70, the night after 11 takes most, as 11.50's
    #: open of 10.35 is only 0.35 under the cost; one bought at 10.30 counts its lower close
    for closes, morning, price, close in (
        ([10.4, 11, 11.5, 9.4, 9.4], 22, "9.90", "10.70"),
        ([10.4, 10.2, 10.2, 9.2, 9.2], 22, "9.18", "10.2"),
    ):
        one = _stress(_bars([10] * 20 + closes))
        (only,) = one.verdict.trades
        woken = only.held[0] + timedelta(morning - 21)
        assert one.gap == Gap(woken, Decimal(price), only, _took("VUSA", 192, close, price))
    #: the worst night of every trade's every night, no other taking more; on a dollar line
    #: the close at the night's rate, the open and the sale's costs at the morning's
    walk = _walk(1, 0.008)  #: its worst night is in its fiftieth trade of sixty-one
    rates, at = _rates(walk), {bar.day: n for n, bar in enumerate(walk)}
    found = _stress(walk, "AAPL", rates)
    takes = []
    for p in found.verdict.trades:
        for n in range(at[p.held[0]], at[p.held[1]]):
            opened, rate = walk[n].close * (1 - TENTH), rates[walk[n + 1].day]
            sold = orders.charges(AAPL, Leg.STOP, p.shares, opened, rate).total
            held = min(p.shares * walk[n].close * rates[walk[n].day], p.paid)
            takes.append(held - p.shares * opened * rate + sold)
    assert found.gap is not None and found.gap.lost == max(takes) > 0


def test_a_rule_with_its_authors_figure_on_file_is_stressed_once_handed_its_reproduction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The stress rung prices by the first rung, so a rule whose figure is on file waits for its
    reproduction there too (O240), and is stressed like any other once handed it."""
    figure = _figure(Fill.CLOSE, *AT_CLOSE)
    monkeypatch.setattr(reproduce, "FIGURES", (figure,))
    bars, made = _flash(), reproduce.reproduce(figure, _author())
    window = Cell("breakout_20_10", VUSA, bars[0].day, bars[-1].day)
    with pytest.raises(ValueError, match="no verdict before its published result"):
        stress.judge(window, bars, TEN_K, POUND)
    assert stress.judge(window, bars, TEN_K, POUND, (made,)).verdict.reproduced == (made,)


def test_the_stress_figures_follow_the_desks_rates_when_they_change(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """One home per number (A4): at doubled rates every figure above still holds, worked out from
    the rates (imported, never copied), and the flash crash takes more."""
    before = _stress(_flash()).episodes[1].made
    names = ("PLAIN_RATE", "US_RATE", "HALF_SPREAD", "SLIPPAGE", "STOP_SLIPS")
    doubled = {name: getattr(orders_parts, name) * 2 for name in names}
    for module in (orders, orders_parts):
        for name, value in doubled.items():
            monkeypatch.setattr(module, name, value, raising=module is orders_parts)
    after = _stress(_flash()).episodes[1].made
    assert before is not None and after is not None and after < before
    test_an_episode_is_replayed_in_pounds_after_costs()
    test_the_gap_is_a_black_swans_fall_in_a_night_times_the_leverage_on_the_worst_night()
    test_a_strategy_and_its_market_give_both_figures_and_the_difference()
