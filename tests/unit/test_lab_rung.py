"""The ladder's first rung: a cell's trades filled at the next open, sized by the desk, priced
under the broker's own schedule; a planted edge passes and a planted non-edge does not."""

from __future__ import annotations

import math
import random
import re
from collections.abc import Sequence
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import book, orders, orders_parts
from desk.broker import Pretend
from desk.lines import LINES, Line
from desk.orders import BROKER, Charges, Order, Settings
from desk.store import Bar
from lab import cell, published, rulebook, rung
from lab.cell import Cell, Trade
from lab.rung import Answer
from lab.spec import Holding

VUSA = next(line for line in LINES if line.symbol == "VUSA")

TEN_K, ZERO = Settings(Decimal(10_000)), Decimal(0)
POUND: rung.Rates = {}  #: a pound line reads no rate
FREE = Charges(ZERO, ZERO, ZERO, ZERO, ZERO)
AAPL = next(line for line in LINES if line.symbol == "AAPL")
#: breakout_20_10 buys on the close of bar 20, over bar 19's high of 10.05, and sells on the
#: close of bar 23, under the low of 9.95 ten days before
SHAPE = [10] * 20 + [10.4, 11, 11, 9.4, 9.4]


def line_of(symbol: str) -> Line:
    """The desk's line of this symbol."""
    return next(line for line in LINES if line.symbol == symbol)


def _bars(closes: Sequence[float]) -> tuple[Bar, ...]:
    """Each bar opens halfway from the close before it, its range half a percent beyond both."""
    bars, last = [], Decimal(str(closes[0]))
    for n, value in enumerate(closes):
        close = Decimal(f"{value:.2f}")
        high, low = max(last, close) * Decimal("1.005"), min(last, close) * Decimal("0.995")
        bars.append(Bar(date(2010, 1, 1) + timedelta(n), (last + close) / 2, high, low, close, 1))
        last = close
    return tuple(bars)


def _walk(seed: int, *pushes: float, days: int = 5000) -> tuple[Bar, ...]:
    """A random walk pulled gently back towards 10; each push is a planted edge for its stretch
    of days, added to each day after a close over the 20 before it: a breakout, then a rise."""
    rng, closes = random.Random(seed), [10.0]  # noqa: S311 - a repeatable test walk, not a secret
    while len(closes) < days * len(pushes):
        up = len(closes) > 20 and closes[-1] > max(closes[-21:-1])
        pull = 0.005 * math.log(closes[-1] / 10)
        push = pushes[len(closes) // days] if up else 0
        closes.append(closes[-1] * (1 + rng.gauss(0, 0.01) + push - pull))
    return _bars(closes)


def _fee(value: Decimal) -> Decimal:
    """One London leg's commission and venue fees at the desk's schedule, read now, never copied."""
    return orders.charges(VUSA, orders.Leg.SALE, 1, value, Decimal(1)).commission


def _charged(
    bought: Decimal,
    sold: Decimal,
    stopped: bool = False,
    fees: bool = True,
    home: str = "PLAIN_RATE",
) -> Charges:
    """A pound line's two legs at the desk's own rates and fees, read now, never copied: each
    leg's fee, half the spread on each leg's value, as much slipping, a stop's sale slipping its
    rate's times over."""
    slips = orders_parts.STOP_SLIPS if stopped else 1
    slip = getattr(orders_parts, home)
    spread = slip * (bought + sold)
    paid = _fee(bought) + _fee(sold) if fees else ZERO
    return Charges(paid, spread, slip * (bought + slips * sold), ZERO, ZERO)


def _judge(
    bars: Sequence[Bar],
    end: int,
    symbol: str = "VUSA",
    rates: rung.Rates = POUND,
    room: Settings = TEN_K,
) -> rung.Verdict:
    record = cell.run(Cell("breakout_20_10", line_of(symbol), bars[0].day, bars[end].day), bars)
    return rung.judge(record, bars, room, rates)


def test_a_trade_is_sized_at_its_close_filled_at_the_next_open_and_stopped_by_the_broker(
    tmp_path: Path,
) -> None:
    bars = _bars(SHAPE)
    (gbp,) = _judge(bars, 24).trades  #: 192 shares sized at 10.40, filled at bar 21's 10.70
    assert gbp.trade == Trade(bars[20].day, bars[23].day)
    assert gbp.held == (bars[21].day, bars[23].day), "filled the next morning; stopped on bar 23"
    assert (gbp.shares, gbp.paid) == (192, Decimal("2054.4")), "192 x 10.70"
    #: bar 23's low of 9.353 reaches the stop 10% under 10.40, so it sells there, not at 9.40
    assert (gbp.received, gbp.gross) == (Decimal("1797.12"), Decimal("-257.28")), "192 x 9.36"
    #: a leg: its fee, half the spread and as much slipping, the stop's sale slipping thrice
    assert gbp.costs == _charged(Decimal("2054.4"), Decimal("1797.12"), stopped=True)
    assert gbp.gain == (Decimal("-257.28") - gbp.costs.total) / Decimal("2054.4")
    #: sold by the rule at the next open of 9.90, clear of the stop: a sale slips once
    (ruled,) = _judge(_bars([*SHAPE[:23], 9.9, 9.9]), 24).trades
    assert (ruled.received, ruled.costs) == (
        Decimal("1900.8"),
        _charged(Decimal("2054.4"), Decimal("1900.8")),
    )
    assert ruled.held == (bars[21].day, bars[24].day), "sold at the open after the rule's sell"
    #: but an open of 8.95, under the stop resting at 9.36, is the stop's sale and slips thrice
    (gapped,) = _judge(_bars([*SHAPE[:23], 9.9, 8]), 24).trades
    assert gapped.costs == _charged(Decimal("2054.4"), Decimal("1718.4"), stopped=True)
    #: a dollar line: sized at the rate of the morning it is sent, each fill at its own day's
    days, dear, cheap = (bars[21].day, bars[23].day), Decimal("0.8"), Decimal("0.75")
    rates = dict(zip(days, (dear, cheap), strict=True))
    (usd,) = _judge(bars, 24, "AAPL", rates).trades
    assert (usd.shares, usd.paid, usd.received) == (240, Decimal("2054.4"), Decimal("1684.8"))
    assert usd.gross == Decimal("-369.6"), "the dollar's fall is in it: 240 x 9.36 x 0.05 more"
    #: bought: 0.96 + 0.616608 to convert; stopped: 0.96980688 with the US sale's own fees +
    #: 0.505149057936; and the spread and slippage of a US line on the same legs
    fees = _charged(Decimal("2054.4"), Decimal("1684.8"), True, False, "US_RATE")
    assert usd.costs.total == Decimal("3.051563937936") + fees.total
    assert _judge(bars, 24, "AAPL", rates | {days[0]: Decimal("0.4")}).trades[0].shares == 480
    #: the desk's own book prices the same two fills to the same pounds and the same costs
    broker = Pretend({AAPL: bars[21:24]}, {})
    broker.open(bars[21].day)
    stop = Decimal("9.36")
    broker.place(Order("20100121-breakout_20_10-AAPL", AAPL, 240, Decimal("10.4"), dear, stop))
    for bar in bars[22:24]:
        broker.open(bar.day)
    book.collect(tmp_path, broker)
    for on, rate in rates.items():
        book.record_rates(tmp_path, on, {"USD": rate})
    (trip,) = book.round_trips(tmp_path, [AAPL])
    assert (trip.gross, trip.costs, trip.sell.price) == (usd.gross, usd.costs, stop)
    for needed in rates:  #: a rate not given, or not a number above nothing, is refused
        bad: tuple[dict[date, Decimal], ...] = (
            {},
            {needed: ZERO},
            {needed: -dear},
            {needed: Decimal("NaN")},
        )
        for wrong in bad:
            given = {d: rate for d, rate in rates.items() if d != needed} | wrong
            with pytest.raises(
                ValueError, match=f"AAPL: no rate of pounds per USD to price {needed}"
            ):
                _judge(bars, 24, "AAPL", given)
    assert (_judge(bars, 24).answer, _judge(bars, 24).t) == (Answer.THIN, None), "one trade"
    assert _judge(bars, 24).broker == BROKER
    cell_key = cell.key(Cell("breakout_20_10", VUSA, bars[0].day, bars[24].day), bars)
    assert _judge(bars, 24).key == cell_key.rung("lab.rung") != cell_key, "stamped by this rung"


def _nights(
    bars: Sequence[Bar], *nights: int, held: Holding = Holding.OVERNIGHT
) -> tuple[rung.Priced, ...]:
    """A hand-worked record: one decision on each named bar's close, its rule's spec so held."""
    record = cell.run(Cell("breakout_20_10", VUSA, bars[0].day, bars[-1].day), bars)
    hand = replace(record, trades=tuple(Trade(bars[n].day, None) for n in nights))
    night = replace(next(iter(rulebook.specs().values())), holding=held)
    published.proven("breakout_20_10")  #: proved, and cached, on its own spec, never the night's
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(rulebook, "specs", lambda: {"breakout_20_10": night})
        return rung.judge(hand, bars, TEN_K, POUND).trades


def test_an_overnight_holding_buys_at_the_close_and_sells_at_the_next_open() -> None:
    #: weekdays from Monday 4 January 2010: bar 18 a Thursday, 19 a Friday, 20 the Monday after
    days = [date(2010, 1, 4) + timedelta(n) for n in range(40)]
    weekdays = [day for day in days if day.weekday() < 5]
    bars = tuple(replace(b, day=d) for b, d in zip(_bars(SHAPE), weekdays, strict=False))
    thu, fri = _nights(bars, 18, 19)
    #: 199 shares sized and bought at Thursday's close of 10.00, sold at Friday's open of 10.00:
    #: a leg's fee, half the spread on each and as much slipping; no stop rests
    assert (thu.shares, thu.paid, thu.received) == (199, Decimal(1990), Decimal(1990))
    assert thu.held == (bars[18].day, bars[19].day)
    assert thu.costs == _charged(Decimal(1990), Decimal(1990))
    #: Friday's close to Monday's open of 10.20 is one trade, the weekend inside it
    assert (fri.paid, fri.received) == (Decimal(1990), Decimal("2029.8"))
    assert fri.held == (bars[19].day, bars[20].day) == (date(2010, 1, 29), date(2010, 2, 1))
    assert fri.costs == _charged(Decimal(1990), Decimal("2029.8"))
    #: future-blind at Friday's close: all of Monday but its open, and every bar after, unread
    later = (replace(bars[20], high=Decimal(99), low=Decimal(1), close=Decimal(2)),)
    assert _nights((*bars[:20], *later), 19) == (fri,) and _nights(bars[:20], 19) == ()
    #: Monday opens at 8.50, through the stop's level of 9.00: the stop's sale, at that open,
    #: slipping thrice
    gap = replace(bars[20], open=Decimal("8.5"), low=Decimal("8.4"))
    (stopped,) = _nights((*bars[:20], gap, *bars[21:]), 19)
    assert stopped.costs == _charged(Decimal(1990), Decimal("1691.5"), stopped=True)


def test_a_same_day_holding_buys_at_the_open_and_sells_at_the_close() -> None:
    bars, day = _bars(SHAPE), Holding.SAME_DAY
    #: decided at bar 19's close of 10.00: 199 shares bought at bar 20's open of 10.20, sold at
    #: its close of 10.40; its stop rests at 9.00 from the buy, under the day's low of 9.95
    (one,) = _nights(bars, 19, held=day)
    assert (one.shares, one.paid, one.received) == (199, Decimal("2029.8"), Decimal("2069.6"))
    assert one.held == (bars[20].day, bars[20].day) and not one.marked
    assert one.costs == _charged(Decimal("2029.8"), Decimal("2069.6"))
    #: a low through the stop sells at its level; an open under it, at that open: slipping thrice
    for low, opened, sold in ((Decimal("8.5"), Decimal("10.2"), 1791), (8, 8.5, "1691.5")):
        down = replace(bars[20], open=Decimal(opened), low=Decimal(low))
        (stopped,) = _nights((*bars[:20], down, *bars[21:]), 19, held=day)
        assert stopped.costs == _charged(199 * Decimal(opened), Decimal(sold), stopped=True)
    #: future-blind: the same-day rule's day-21 decision is made without bar 21, and its price
    #: reads no bar after its day
    same = replace(next(iter(rulebook.specs().values())), holding=day)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(rulebook, "specs", lambda: {"breakout_20_10": same})
        whole, short = [
            cell.run(Cell("breakout_20_10", VUSA, b[0].day, b[-1].day), b).trades
            for b in (bars, bars[:21])
        ]
    assert [t.bought for t in whole] == [bars[20].day, bars[21].day], "one trade a day held"
    assert [t.bought for t in short] == [bars[20].day]
    later = (replace(bars[22], open=Decimal(1), low=Decimal(1), close=Decimal(1)),)
    assert _nights((*bars[:22], *later), 20, held=day) == _nights(bars[:22], 20, held=day)
    assert _nights(bars[:21], 20, held=day) == ()


def test_a_planted_edge_passes_and_a_planted_non_edge_does_not() -> None:
    for seed in range(8):
        edge, none = _judge(_walk(seed, 0.008), -1), _judge(_walk(seed, 0), -1)
        assert edge.answer is Answer.PASS and len(edge.trades) >= rung.MIN_TRADES, (seed, edge.t)
        assert none.answer is Answer.FAIL and none.t is not None and none.t < 1, (seed, none.t)
        #: the same loser on too few trades has not failed: there is not enough evidence
        few = _judge(_walk(seed, 0)[:1500], -1)
        assert 2 <= len(few.trades) < rung.MIN_TRADES and few.answer is Answer.THIN, seed
        assert not few.passed and few.t is not None and few.t < 1, (seed, few.t)
    #: between these: 29 trades are not enough evidence, however strong, and 30 are
    short, thirty = _judge(_walk(0, 0.008)[:2350], -1), _judge(_walk(0, 0.008)[:2400], -1)
    assert len(short.trades) == 29 and short.t is not None and short.t > rung.T_PASS
    assert not short.passed and short.answer is Answer.THIN
    assert len(thirty.trades) == 30 and thirty.passed


def test_two_faint_walks_land_either_side_of_the_bar_at_the_desks_rates() -> None:
    """Pinned at today's rates, never re-run at others (R-RUNNER-592): 1.988 fails, 2.016 passes."""
    faint, just = _judge(_walk(501, 0.006), -1), _judge(_walk(119, 0.006), -1)
    assert faint.t is not None and Decimal("1.98") < faint.t < rung.T_PASS, faint.t
    assert faint.answer is Answer.FAIL and not faint.passed
    assert just.t is not None and rung.T_PASS < just.t < Decimal("2.03") and just.passed, just.t


def test_one_more_trade_is_planted_at_the_rules_own_stop_and_is_no_trade_counted() -> None:
    made = _judge(_walk(0, 0.008), -1)
    assert all(p.stopped is not None and p.stopped < p.gain for p in made.trades)
    assert made.gains[-1] == min(p.stopped for p in made.trades if p.stopped is not None)
    assert made.gains[:-1] == tuple(p.gain for p in made.trades), "the trades' own gains, unmoved"
    assert len(made.gains) == len(made.trades) + 1 and rung.planted([]) == ()


def test_an_edge_the_costs_eat_is_rejected() -> None:
    #: a holding (a fifth of the room) whose least London fee is 3% of it on each leg
    holding = _fee(Decimal(1)) / Decimal("0.03")
    eaten = _judge(_walk(0, 0.008), -1, room=Settings(5 * holding))
    before = rung.standard_errors([p.gross / p.paid for p in eaten.trades])
    assert before is not None and before > 3 and eaten.t is not None and eaten.t < 0


def test_the_mean_is_judged_in_standard_errors_of_the_sample() -> None:
    three = rung.standard_errors([Decimal(1), Decimal(2), Decimal(3)])
    assert three == Decimal(12).sqrt(), "2 over the root of 1 / 3"
    assert rung.standard_errors([Decimal(1)]) is None
    with pytest.raises(ValueError, match="no spread"):
        rung.standard_errors([Decimal(1), Decimal(1)])


def test_a_record_is_judged_only_on_the_bars_that_made_it() -> None:
    bars = _bars(SHAPE)
    record = cell.run(Cell("breakout_20_10", VUSA, bars[0].day, bars[24].day), bars)
    with pytest.raises(ValueError, match="did not make the record"):
        rung.judge(record, (replace(bars[0], close=Decimal(9)),) + bars[1:], TEN_K, POUND)


def test_a_share_dearer_than_the_room_is_a_refused_verdict_and_the_only_catch_of_it_in_lab() -> (
    None
):
    bars = _bars([c * 999 for c in SHAPE])  #: one share costs more than the room of 2000 pounds
    done = _judge(bars, 24, room=Settings(Decimal(2000)))
    assert done.refused and done.trades == () and done.t is None
    assert done.refusal is not None and "one share costs more" in done.refusal
    assert not _judge(_bars(SHAPE), 24).refused, "a share that fits is priced as before"
    catches = [
        p.name
        for p in Path("lab").glob("*.py")
        if re.search(r"except[^\n]*\bDeclined\b", p.read_text(encoding="utf-8"))
    ]
    assert catches == ["rung.py"], "the refusal is judged once, where the verdict is made"
    fault = r"except[^:]*\bRefused\b"  #: the runner's fault pattern (R-RUNNER-186)
    assert not re.search(fault, Path("lab/rung.py").read_text(encoding="utf-8"))


def test_a_trade_open_at_the_windows_end_is_priced_at_the_last_close_with_its_exit_costs() -> None:
    """His 29 Nov (c): still held at the end, it is sold at the last close with a sale's costs."""
    bars = _bars(SHAPE)
    held = _judge(bars, 22)  #: bought at bar 21's open of 10.70, held at bar 22's close of 11
    (open_,) = held.trades
    assert (open_.trade.sold, open_.held, held.marked) == (None, (bars[21].day, bars[22].day), 1)
    assert (open_.paid, open_.received) == (Decimal("2054.4"), Decimal(2112)), "192 x 11"
    #: a leg's fee, half the spread on each and as much slipping once
    assert open_.costs == _charged(Decimal("2054.4"), Decimal(2112))
    #: a dollar line's marked sale converts at its own day's rate, as any sale does
    rates = {bars[21].day: Decimal("0.8"), bars[22].day: Decimal("0.75")}
    (usd,) = _judge(bars, 22, "AAPL", rates).trades
    assert usd.marked and usd.received == 240 * Decimal(11) * Decimal("0.75")
    assert usd.costs.currency > 0
    #: sold by the rule on the last bar, its stop reached that day: the stop's sale, not marked
    (stopped,) = (last := _judge(bars, 23)).trades
    assert (last.marked, stopped.held[1], stopped.received) == (0, bars[23].day, Decimal("1797.12"))


def test_a_rungs_costs_follow_the_desks_rates_when_they_change(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One home per number (A4): at doubled rates every pinned cost above still holds."""
    before = _judge(_bars(SHAPE), 24).trades[0].costs
    names = ("PLAIN_RATE", "US_RATE", "HALF_SPREAD", "SLIPPAGE", "STOP_SLIPS")
    doubled = {name: getattr(orders_parts, name) * 2 for name in names}
    for module in (orders, orders_parts):
        for name, value in doubled.items():
            monkeypatch.setattr(module, name, value, raising=module is orders_parts)
    assert _judge(_bars(SHAPE), 24).trades[0].costs.spread == 2 * before.spread
    test_a_trade_is_sized_at_its_close_filled_at_the_next_open_and_stopped_by_the_broker(tmp_path)
    test_an_overnight_holding_buys_at_the_close_and_sells_at_the_next_open()
    test_a_planted_edge_passes_and_a_planted_non_edge_does_not()
    test_a_trade_open_at_the_windows_end_is_priced_at_the_last_close_with_its_exit_costs()


def test_a_legs_pounds_and_costs_are_priced_only_by_the_first_rung() -> None:
    """One home prices a leg (pattern 8): neither holding nor intraday keeps its own copy."""
    from lab import holding, intraday  # noqa: PLC0415 - the modules whose copies must be gone

    assert not hasattr(holding, "_leg") and not hasattr(intraday, "_leg")
    price, leg = Decimal("12.34"), orders.Leg.BUY
    value, costs = rung.leg(VUSA, POUND, 7, leg, price, date(2020, 1, 2))
    assert (value, costs) == (7 * price, orders.charges(VUSA, leg, 7, price, Decimal(1)))


def test_a_rule_with_no_closed_trade_on_its_line_is_thin_never_a_fault() -> None:
    """His ruling, 11 Dec ("Yes, unless never trades"): no trade on a line is not enough evidence
    (LAD-06), on every rung and as the row's one answer, so the set's FAULT share leaves it out;
    a rule that trades on no line of the set is the folds rung's FAULT (`test_lab_folds.py`)."""
    from lab import deflated, verdict  # noqa: PLC0415 - lab.verdict reads lab.market, read here

    bars = _bars(SHAPE)
    #: bought on the last close, its buy never fills; and its one buy still held at the end
    for end, trades in ((20, 0), (22, 1)):
        first = _judge(bars, end)
        assert (len(first.trades), first.answer) == (trades, Answer.THIN), end
        (one,) = deflated.judge([first], 1)
        said = {name: a for name, (a, _) in verdict.named(first, one).items()}
        said |= {r.name: r.judge(first, bars, POUND)[0] for r in rung.found()[0]}
        assert Answer.FAULT not in said.values(), (end, said)
        assert verdict.answered(said, one.yearly) == Answer.THIN.name, (end, said)
    #: the desk's sizing refusing the line is still a FAULT: one share costs more than the room
    refused = _judge(_bars([c * 999 for c in SHAPE]), 24, room=Settings(Decimal(2000)))
    assert refused.refused and refused.answer is Answer.FAULT


def test_a_rule_still_holding_its_only_buy_at_the_windows_end_says_so_in_its_thin_reason() -> None:
    """EPON, 10 Dec: a rule that bought once and never sold reads as a quiet line no more; its
    reason names the buy and the window's end, and no answer changes."""
    from lab import deflated, verdict  # noqa: PLC0415 - lab.verdict reads lab.market, read here

    rising = [10] * 20 + [10.4 + n / 10 for n in range(10)]
    for closes, bought in ((rising, True), ([10] * 30, False)):
        bars = _bars(closes)
        first = _judge(bars, 29)  #: bought at bar 21's open, held rising to bar 29's close
        reason = verdict.named(first, deflated.judge([first], 1)[0])["first"][1]
        held = f"bought {bars[21].day}, still held at {bars[29].day}: no trade closed"
        assert first.answer is Answer.THIN
        assert (held in reason, "bought" in reason) == (bought, bought), reason
