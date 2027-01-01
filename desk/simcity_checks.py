"""simcity_checks - SIMCITY'S PROMISES BESIDE THE DAYS: a gap opened through a resting stop, a
stop moved and a sale weighed against the gap limit, and the night's reckoning of the round trips
(their stories, the profit cut each way, currency apart from trading, interest on idle cash)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from datetime import date
from decimal import Decimal, localcontext
from functools import partial
from typing import TypeVar

from desk import book, halt, orders, strategy
from desk.broker import Fill
from desk.lines import Line
from desk.orders import Charges, Order, pennies
from desk.simcity_world import _Life, widen
from desk.store import Bar

T = TypeVar("T")
Archive = Mapping[Line, Sequence[Bar]]
THROUGH = "a gap opens below a resting stop"
SELLS_AT_OPEN = "a gap through a stop sells at the open below it"  #: the promise a weekend breaks
RECORDED = "the day of a gap through a stop is recorded"
HALTS = "a gap past the loss limit halts buying as the stop's sale is collected"
CHARGED = "each closed trade carries the cost model's charge for its buy and its sale"
BELOW = Decimal("0.9")  #: the gap scenario's open, against the stop it jumps


def _trading(stops: Mapping[str, T], market: Archive, on: date) -> dict[str, T]:
    """The resting stops of the lines with a bar on the day: a holiday has none to open under."""
    open_today = {x.symbol for x, bars in market.items() if any(b.day == on for b in bars)}
    return {symbol: held for symbol, held in stops.items() if symbol in open_today}


def _through(life: _Life, on: date) -> bool:
    """A held line opens below its resting stop: the stop sells at the open, not at its level,
    and the day's record counts the loss beyond the stop. False when no stop rests on a line
    that trades today: the day is lived plain, and the gap still owed."""
    stops = _trading(life.pretend.resting_stops(), life.market, on)
    if not stops:
        life.live(on)  #: a holiday of the stopped lines is still a session to record
        return False
    symbol, (shares, level) = next(iter(stops.items()))
    start = pennies(level * BELOW)
    life.market = {
        x: tuple(widen(b, start) if x.symbol == symbol and b.day == on else b for b in bars)
        for x, bars in life.market.items()
    }
    life.pretend.reopen(on, life.market)
    life.pretend.retest(symbol, on)
    record = life.live(on)
    sold = [
        f for f in book.fills(life.desk) if f.symbol == symbol and f.day == on and f.quantity < 0
    ]
    life.promise(
        SELLS_AT_OPEN, [f.price for f in sold] == [start + (life.planted == SELLS_AT_OPEN)]
    )
    life.promise(RECORDED, (record.profit is not None) != (life.planted == RECORDED))
    buys = {f.order_id: f for f in book.fills(life.desk) if f.quantity > 0}
    for sale in sold:
        if (buy := buys.get(sale.order_id.removesuffix("-stop"))) is None:
            continue  #: a sale the stop of no buy of this book made
        line = next(x for x in life.market if x.symbol == symbol)
        priced = Order(
            buy.order_id,
            line,
            shares,
            buy.price,
            life.rates[line.currency],
            orders.stop_under(line, buy.price),
        )
        halted = halt.gaps_on(life.desk, sale.order_id)
        owed = orders.gapped(priced, sale.price, life.room)
        life.promise(HALTS, halted == (owed != (life.planted == HALTS)))
    return True


def _stops(life: _Life) -> None:
    """The first stop resting is moved to the level it has, and a buy sized at that stop is sold
    at its own price: no scenario's draw decides whether these parts run (R-RUNNER-391)."""
    symbol, (shares, level) = next(iter(life.pretend.resting_stops().items()))
    life.pretend.restop(symbol, level)
    life.promise(
        "a stop moved to its own level stays there",
        life.pretend.resting_stops()[symbol][1] == level,
    )
    line = next(x for x in life.market if x.symbol == symbol)
    order = Order(f"stops-{symbol}", line, shares, level * 2, life.rates[line.currency], level)
    kept = orders.gap_loss(order, order.price) == 0 and not orders.gapped(
        order, order.price, life.room
    )
    life.promise("a sale at the price it was sized at loses nothing to a gap", kept)
    life.promise("a trade gaining nothing is flagged thin", orders.thin(order, Decimal(0)))
    gain = orders.expected_gain(life.market[line], order)
    life.promise("a trade expects a gain of no less than nothing", gain >= 0)
    buy = strategy.Decision("rule", symbol, life.records[-1].day, strategy.Action.BUY)
    price, fx, held = Decimal(100), life.rates[line.currency], book.positions(life.desk)
    gap = orders.stop_under(line, price) - 1  #: the live price gaps under the signal's stop
    try:
        orders.size(buy, line, price, fx, life.room, held, gap)
        refused = False
    except orders.Refused:
        refused = True
    life.promise("a gap down past the stop refuses the buy", refused)
    tight = orders.zoo_level(line, price, life.market[line])
    life.promise(
        "a zoo rule's stop rests under the price, never under the 10% floor",
        orders.stop_under(line, price) <= tight < price,
    )
    traded = orders.traded_value(life.market[line], fx)
    try:
        bought = orders.size(buy, line, price, fx, life.room, {}, None, traded).quantity
    except orders.Refused:
        bought = 0
    life.promise(
        "a buy is held to a hundredth of the traded pounds", bought * price * fx <= traded / 100
    )


def _apart(life: _Life, trips: tuple[book.RoundTrip, ...]) -> bool:
    """BIC-04: the trips' gross is their trading at the buy's rate plus the currency's move."""
    money = {line.symbol: line.currency for line in life.market}

    def rate(currency: str, _day: date) -> Decimal:
        """The night's own pound, the same every day."""
        return life.rates[currency]

    traded = sum(
        (
            -t.sell.quantity * (t.sell.price - t.buy.price) * rate(money[t.buy.symbol], t.buy.day)
            for t in trips
        ),
        Decimal(0),
    )
    gross = sum((t.gross for t in trips), Decimal(0))
    unit = {line.symbol: Decimal(1) for line in life.market}
    held = partial(book.open_currency_gain, life.desk, life.market)
    return traded + book.currency_gain(life.market, trips, rate) == gross and all(
        held({k: v * 2 for k, v in unit.items()}, d, rate) == 2 * held(unit, d, rate)
        for d in {t.sell.day for t in trips}
    )


def _charged(life: _Life, trips: tuple[book.RoundTrip, ...]) -> bool:
    """Each trip's costs, worked out again from the ledger's own fills by the one cost model: its
    share of the whole buy's and of the whole sale's, a stop's sale at a stop's slip."""
    lines = {line.symbol: line for line in life.market}
    fills = {f.execution_id: f for f in book.fills(life.desk)}

    def share(part: Fill) -> Charges:
        fill, line = fills[part.execution_id], lines[part.symbol]
        leg, whole = orders.leg_of(fill.order_id, fill.quantity), abs(fill.quantity)
        quoted = orders.is_intraday(fill.order_id) and line.symbol in orders.QUOTED
        fee = orders.charges(line, leg, whole, fill.price, life.rates[line.currency], quoted)
        return fee.part(abs(part.quantity), whole)

    return all(t.costs == share(t.buy) + share(t.sell) for t in trips)


def _told(life: _Life, trips: tuple[book.RoundTrip, ...]) -> bool:
    """Each trip has its story, and the profit attributed by line, and by days held, is each the
    trips' own total; currency and trading add up to the gross (BIC-04). Apart from that answer,
    each trip's costs are promised to be the cost model's own (CHARGED)."""
    life.promise(CHARGED, _charged(life, trips))
    cuts = (  # strategy, line, holding time, cost: each cut of the profit table (TRD-12)
        lambda t: orders.strategy_of(t.buy.order_id),
        lambda t: t.buy.symbol,
        lambda t: (t.sell.day - t.buy.day).days,
        lambda t: t.costs.total,
    )
    with localcontext() as exact:  # profits carry 28 digits: grouped sums must not round apart
        exact.prec = 60
        totals = [sum(book.attributed(trips, by).values(), Decimal(0)) for by in cuts]
        every = sum((t.profit for t in trips), Decimal(0))
    whole = len(book.told(trips, life.market)) == len(trips)
    chained = all(c.order_id and c.bar_day <= c.session for c in book.chains(life.desk))
    return (
        whole
        and chained
        and _apart(life, trips)
        and _earns(life, trips)
        and all(total == every for total in totals)
    )


def _earns(life: _Life, trips: Iterable[book.RoundTrip]) -> bool:
    """BIC-03: on the first fill day no rate pays nothing, and a rate pays on idle cash: more
    than nothing, and less than a day's interest on the desk's whole capital (life.room): the
    day's buys spent some of it."""
    day = min((t.buy.day for t in trips), default=None)
    if day is None:
        return True
    yearly, capital = Decimal("0.0365"), life.room.capital
    args = (life.desk, life.market, capital)
    earned = book.interest(*args, yearly, day, day)
    return 0 < earned < capital * yearly / 365 and not book.interest(*args, Decimal(0), day, day)
