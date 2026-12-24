"""THE SEVEN SCENES, as approved by the operator on 13 November 2026 (docs/SCENES.md).

One test per scene, in the scene's own order and words. Each runs on the tiny synthetic
rehearsal data in rehearsal.py with a fixed clock, so it gives the same answer on any
machine, every time.
A scene that is not yet passing must stop at a part of the desk that raises
NotImplementedError; check.py turns any other failure red.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import astuple
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from rehearsal import (
    BAD,
    CLEAN,
    LAST,
    LINES,
    SESSIONS,
    SPOILT,
    TODAY,
    WRONG_UNIT,
    before,
)

from desk import book, day, orders, store, strategy, venues
from desk.broker import Crash, Fault, Pretend
from desk.lines import YARDSTICK

# ---------------------------------------------------------------- the money

SETTINGS = orders.Settings(capital=Decimal(10_000))
#: The lived months' room: ten parts of the capital, ten lines at once. With no third sold and
#: no stop trailed (his 22 Dec), the five hold what they buy, so five parts left four London lines
#: in the room for all fourteen months and no US line was ever bought (money-five-run-faithfully).
LIVED = orders.Settings(capital=Decimal(10_000), holdings=10, lines=10)
RATES = {"GBP": Decimal(1), "USD": Decimal("0.79")}  #: pounds per unit, every rehearsal day
#: The rehearsal data with the desk's one yardstick for "simply holding the market" among its
#: lines, as it is among the twenty: here it follows a London line's prices.
MARKET = {**CLEAN, YARDSTICK: CLEAN[LINES[1]]}


def _order(symbol: str) -> orders.Order:
    """Ten shares of a London line at its last close, with its stop at 30."""
    line = next(line for line in LINES if line.symbol == symbol)
    return orders.Order(f"o-{symbol}", line, 10, CLEAN[line][-1].close, Decimal(1), Decimal(30))


def _run_days(root: Path, broker: Pretend, days: Sequence[date]) -> list[day.Record]:
    """Each day whole, from the data saved by its end: its own bars, and none after."""
    records = []
    for on in days:
        broker.open(on)
        saved = before(MARKET, on + timedelta(days=1))
        records.append(day.run(root, saved, broker, LIVED, on, RATES))
    return records


# ---------------------------------------------------------------- the scenes


def _judged() -> tuple[dict[str, tuple[store.Bar, ...]], list[store.Parked]]:
    """The spoilt archive through the store's one judgement: each line's bars, the lines parked."""
    kept, parked = {}, []
    for line, answer in SPOILT.items():
        bars, _, park = store.judge(line, answer, TODAY)
        kept[line.symbol] = tuple(bars)
        parked += [park] if park else []
    return kept, parked


def test_scene_1_the_days_data_is_clean_or_the_line_is_parked() -> None:
    kept, parked = _judged()

    assert [(p.symbol, p.day) for p in parked] == [(BAD.symbol, TODAY)]
    assert parked[0].reason.strip(), "a parked line names its reason"
    for line in LINES:
        if line != BAD:
            assert kept[line.symbol] == CLEAN[line], f"{line.symbol} incomplete"
    assert WRONG_UNIT not in kept[BAD.symbol], "the bad bar was kept"
    days = [b.day for b in kept[BAD.symbol]]
    assert days == sorted(set(days)), "a date is kept twice"


def test_scene_2_the_decision_cannot_see_the_future() -> None:
    every_bar, parked = _judged()
    skip = {p.symbol for p in parked}
    trading = [line.symbol for line in LINES if line.symbol not in skip]
    bars = {symbol: every_bar[symbol] for symbol in trading}

    every = strategy.decide(bars)
    names = {d.strategy for d in every}
    assert len(trading) == 19 and len(names) == 5
    days = {line.symbol: venues.sessions(line.venue, SESSIONS[0], SESSIONS[-1]) for line in LINES}
    assert len(every) == len(names) * sum(
        len(days[symbol]) for symbol in trading
    ), "a line or a day of its own venue's went unanswered"
    for cut in SESSIONS:
        blind = {s: tuple(bar for bar in b if bar.day <= cut) for s, b in bars.items()}
        assert set(strategy.decide(blind)) == {
            d for d in every if d.day <= cut
        }, f"the decisions up to {cut} changed when the later bars were deleted"


def test_scene_3_a_size_and_a_stop_from_one_number() -> None:
    line = LINES[10]
    buy = strategy.Decision("any", line.symbol, LAST, strategy.Action.BUY)
    price, fx = Decimal("50.25"), Decimal("0.79")  #: dollars, and pounds per dollar

    order = orders.size(buy, line, price, fx, SETTINGS, {})
    assert order.quantity > 0 and (order.line, order.price, order.fx) == (line, price, fx)
    spend = orders.cost(order)
    assert order.quantity * price * fx < spend <= SETTINGS.capital, "pounds, currency cost counted"
    orders.gate(order, SETTINGS, {})

    #: one penny less than this order costs: the sizer and the gate must both move
    less = orders.Settings(capital=spend - Decimal("0.01"))
    assert (
        orders.size(buy, line, price, fx, less, {}).quantity < order.quantity
    ), "sizer did not move"
    with pytest.raises(orders.Refused):
        orders.gate(order, less, {})
    with pytest.raises(TypeError):
        orders.Order("o-1", line, 10, price, fx)  # type: ignore[call-arg]
    for stop in (Decimal(0), price):
        with pytest.raises(ValueError, match="stop"):
            orders.Order("o-1", line, 10, price, fx, stop)


def test_scene_4_the_order_is_sent_and_the_stop_rests_at_the_broker(tmp_path: Path) -> None:
    faults = {
        "L02": Fault.REJECT,
        "L03": Fault.PARTIAL,
        "L04": Fault.DISCONNECT,
        "L06": Fault.CRASH,
    }
    broker = Pretend(CLEAN, faults)
    broker.open(LAST)

    sent: dict[str, book.Sent] = {}
    #: five orders of ten, each about 167 pounds to its stop: a capital whose 3% holds them all
    wide = orders.Settings(capital=Decimal(100_000))
    for symbol in ("L01", "L02", "L03", "L04"):
        sent[symbol] = book.send(tmp_path, broker, _order(symbol), wide)
    assert sent["L01"].filled == 10 and sent["L01"].reason is None
    assert 0 < sent["L03"].filled < 10
    for symbol in ("L02", "L03", "L04"):
        assert sent[symbol].reason, f"{faults[symbol].value} on {symbol} passed in silence"

    with pytest.raises(orders.Refused):
        book.send(tmp_path, broker, _order("L05"), orders.Settings(capital=Decimal(1)))
    assert "o-L05" not in broker.submitted(), "an order went round the pre-trade gate"

    with pytest.raises(Crash):
        book.send(tmp_path, broker, _order("L06"), wide)
    book.send(tmp_path, broker, _order("L06"), wide)  #: the desk restarts and sends again
    assert broker.submitted().count("o-L06") == 1, "an order was sent twice"

    assert book.fills(tmp_path) == broker.fills(), "the ledger is not the broker's fills"
    held = dict(broker.holdings())
    assert held["L01"] == 10 and held["L06"] == 10
    assert broker.resting_stops() == {
        s: (n, Decimal(30)) for s, n in held.items()
    }, "a position without its stop, or a stop of the wrong size or level"


def test_scene_5_the_position_is_closed(tmp_path: Path) -> None:
    #: the whole fourteen months: the rules need months of history before they trade
    broker = Pretend(CLEAN, {})
    for on in sorted({bar.day for bars in CLEAN.values() for bar in bars})[1:]:
        broker.open(on)
        day.trade(tmp_path, before(CLEAN, on), broker, SETTINGS, on, RATES)

    trips = book.round_trips(tmp_path, LINES)
    assert any(
        not trip.sell.order_id.endswith("-stop") for trip in trips
    ), "no round trip closed by the strategy's own rule: a buy and its sale"
    ids = {fill.execution_id for fill in broker.fills()}
    opens = {(s, bar.day): bar.open for line in CLEAN for s in [line.symbol] for bar in CLEAN[line]}
    assert all(f.price <= opens[f.symbol, f.day] for f in broker.fills() if f.quantity < 0)
    assert all(
        f.price == opens[f.symbol, f.day] for f in broker.fills() if f.quantity > 0
    ), "a buy filled away from the market's price: the spread and slippage are charged beside it"
    pounds = {line.symbol for line in LINES if line.currency == "GBP"}
    for trip in trips:
        if trip.buy.symbol in pounds:
            assert trip.gross == (trip.sell.price - trip.buy.price) * trip.buy.quantity
        assert trip.buy.symbol == trip.sell.symbol and trip.buy.quantity == -trip.sell.quantity > 0
        assert {trip.buy.execution_id, trip.sell.execution_id} <= ids, "an id not the broker's"
        costs = trip.costs
        assert min(costs.commission, costs.spread, costs.slippage) > 0, "a cost never charged"
        assert (costs.currency > 0) == (trip.buy.symbol not in pounds), "pounds converted, or not"
        assert trip.profit == trip.gross - costs.total, "a profit not after all costs"
    assert {t.buy.symbol for t in trips if t.costs.uk_taxes} == {
        line.symbol for line in LINES if line.uk_tax
    }, "UK tax charged on a line that pays none, or not on the UK share"
    assert any(
        trip.costs.slippage > trip.costs.spread for trip in trips
    ), "no stop's sale among the trips, slipping further than a sale at the market"


def test_scene_6_the_book_is_the_brokers(tmp_path: Path) -> None:
    #: every line's first order is rejected: the desk meant to buy and did not
    broker = Pretend(MARKET, {line.symbol: Fault.REJECT for line in MARKET})
    held = 0
    for on in SESSIONS[1:-1]:  #: the fourteen months, the two books side by side every day
        (record,) = _run_days(tmp_path, broker, [on])
        assert record.mismatches == () and record.profit is not None, f"{on}: no plain number"
        ours = book.positions(tmp_path)
        assert ours == dict(broker.holdings()) == dict(broker.stops()), f"{on}: not the broker's"
        held += bool(ours)
    assert held, "nothing was ever held, so the two books agreed about nothing"

    broker.inject("L07", 7)
    (last,) = _run_days(tmp_path, broker, SESSIONS[-1:])
    assert last.mismatches == ("L07",), "a position the desk does not know about went unseen"
    assert last.profit is None, "a mismatched day was reported as a plain number"


def test_scene_7_a_day_that_counts_and_the_same_day_replayed(tmp_path: Path) -> None:
    broker = Pretend(MARKET, {})
    records = _run_days(tmp_path, broker, SESSIONS[1:])

    assert all(r.mismatches == () and r.profit is not None for r in records)
    charged = [sum(column) for column in zip(*(astuple(r.costs) for r in records), strict=True)]
    assert all(total > 0 for total in charged), "a cost line was never charged"
    assert any(r.market != 0 for r in records), "what holding the market earned is missing"
    #: the market's figure is the capital in the yardstick, from each close to the next
    bars = MARKET[YARDSTICK]
    moves = sum((b.close / a.close - 1 for a, b in zip(bars, bars[1:], strict=False)), Decimal(0))
    near = len(records) * Decimal("0.005")  #: each day is rounded once, to the penny
    held = sum((r.market for r in records), Decimal(0))
    assert abs(held - LIVED.capital * moves) <= near, "the market's figure not the yardstick's"
    #: the book ends flat, so the days' profits are the round trips', a day's rounding apart
    trips = sum((trip.profit for trip in book.round_trips(tmp_path, MARKET)), Decimal(0))
    days = sum((r.profit for r in records if r.profit is not None), Decimal(0))
    assert book.positions(tmp_path) == {} and trips != 0
    assert abs(days - trips) <= near, "the days' profits are not the ledger's"
    dealt = {fill.day for fill in book.fills(tmp_path)}
    assert any(r.profit for r in records if r.day not in dealt), "a holding's own day in no record"
    assert day.records(tmp_path) == tuple(records), "the days not kept as they were published"
    again = _run_days(tmp_path / "again", Pretend(MARKET, {}), SESSIONS[1:])
    assert again == records, "the same days replayed from the saved data gave other records"
    with pytest.raises(TypeError):
        orders.Charges(Decimal(1), Decimal(1), Decimal(1), Decimal(1))  # type: ignore[call-arg]


def test_golden_run_replays_the_fourteen_months_to_the_penny(tmp_path: Path) -> None:
    """The reference run (TST-21, GOV-09, canon B5): a size, stop or threshold that moves a
    figure here fails until the new figures are explained in docs/DECISIONS.md and re-pinned."""
    broker = Pretend(MARKET, {})
    records = _run_days(tmp_path, broker, SESSIONS[1:])
    trips = book.round_trips(tmp_path, MARKET)
    penny = Decimal("0.01")
    golden = (
        len(records),
        len(broker.fills()),
        len(trips),
        sum((r.profit for r in records if r.profit is not None), Decimal(0)),
        sum((t.costs.total for t in trips), Decimal(0)).quantize(penny),
        sum((r.market for r in records), Decimal(0)),
    )
    #: money-heat-cap: 3% open risk held the Feb-Jun 2025 fall to 8 losers, under the fall halt
    #: money-five-buys-no-added-trend-gate: the five buy under a falling index, three fills more
    #: money-five-run-faithfully-scene-seven-whole (his 22 Dec): no third sold, no stop trailed,
    #: room of ten parts: 40 fills in 20 round trips, a US line among them; on the one cost
    #: table by type of line (24 Dec), 24.10 pounds less in costs than the old schedule
    assert golden == (310, 40, 20, Decimal("345.59"), Decimal("132.87"), Decimal("783.73"))
