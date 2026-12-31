"""book_held - WHAT IS HELD ON EVERY SIDE, IN POUNDS PAID: the cost of the shares still held,
for the pot (no borrowing) and for the five-times funds' share of it. desk.book's send asks."""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

from desk.book_fills import _rate_owed, positions, round_trips
from desk.book_parts import pounds_per
from desk.book_parts2 import _fx, _sizes, fills, levels
from desk.broker import Fill
from desk.lines import TRADED, Line
from desk.orders import Leg, Order, Refused, Sale, Settings, charges, cost
from desk.orders_size import FIVE_TIMES
from desk.risk import Unrated


def _fee(line: Line | None, buy: Fill, fx: Decimal, row: list[str] | None) -> Decimal:
    """The commission, conversion and tax a buy paid, a share: by the cost model, or for a line
    that has left the master by the cost kept as it was sized (row), if it was kept."""
    if line is not None:
        paid = charges(line, Leg.BUY, buy.quantity, buy.price, fx)
        return (paid.commission + paid.currency + paid.uk_taxes) / buy.quantity
    return Decimal(row[5]) / int(row[1]) - Decimal(row[2]) * Decimal(row[3]) if row else Decimal(0)


def _held_buys(root: Path) -> Iterator[tuple[Fill, int]]:
    """Each buy with shares still held on any side, and how many: sales close the oldest."""
    held = positions(root)
    for buy in (f for f in reversed(fills(root)) if f.quantity > 0 and held.get(f.symbol)):
        shares = min(held[buy.symbol], buy.quantity)
        held[buy.symbol] -= shares
        yield buy, shares


def _pounds(root: Path, lines: tuple[Line, ...]) -> Callable[[Fill], Decimal]:
    """Pounds per unit of a buy's currency; one not known at its most: no unit is over a pound
    (Order)."""
    kept, per, money = levels(root), pounds_per(root), {x.symbol: x.currency for x in lines}

    def pounds(buy: Fill) -> Decimal:
        fx = _fx(buy, money.get(buy.symbol, "a currency not listed"), kept, per)
        return Decimal(1) if isinstance(fx, Unrated) else fx

    return pounds


def _five_times(
    root: Path, order: Order | Sale, at_work: Callable[[], Mapping[str, Decimal]]
) -> Decimal | None:
    """The pounds paid for the five-times funds held on every side (his 22 Dec), and those of the
    five-times buys still at work (at_work: book.working), for a five-times buy alone (else None).
    A held line the master does not list refuses the buy: whether it is five-times cannot be
    told."""
    if isinstance(order, Sale) or order.line.leverage < FIVE_TIMES:
        return None
    lines = tuple(dict.fromkeys((*TRADED, order.line)))
    leverage, pounds = {x.symbol: x.leverage for x in lines}, _pounds(root, lines)
    if unlisted := sorted(positions(root).keys() - leverage.keys()):
        raise Refused(
            f"{order.order_id}: the five-times funds cannot be counted: {unlisted[0]} is not listed"
        )
    held = (
        shares * buy.price * pounds(buy)
        for buy, shares in _held_buys(root)
        if leverage[buy.symbol] >= FIVE_TIMES
    )
    kept = levels(root)
    working = (pounds for name, pounds in at_work().items() if f"{name}-five" in kept)
    return sum((*held, *working), Decimal(0))


def _booked(root: Path, lines: tuple[Line, ...], pounds: Callable[[Fill], Decimal]) -> Decimal:
    """The realised profit or loss, less the price and costs paid for the shares held on all sides
    (the newest buys': sales close the oldest). A sold line that has left the master stops no
    other: its loss, costs apart, counts and its gain never. A sale owed its rate is refused."""
    ledger, listed = fills(root), {x.symbol: x for x in lines}
    sold, owed = {f.symbol for f in ledger if f.quantity < 0}, set(_rate_owed(root, lines))
    if late := [f.order_id for f in ledger if f.symbol in sold and f.execution_id in owed]:
        raise ValueError(f"no rate in pounds for {late[0]}")
    paid, fees, sizes = dict.fromkeys(positions(root), Decimal(0)), Decimal(0), _sizes(root)
    for buy, shares in _held_buys(root):
        fx = pounds(buy)
        paid[buy.symbol] += shares * buy.price * fx
        fees += shares * _fee(listed.get(buy.symbol), buy, fx, sizes.get(buy.order_id))
    made = sum((x.profit for x in round_trips(root, lines, strict=False)), Decimal(0))
    for symbol in sold - listed.keys():
        out = fx = Decimal(0)
        for f in (f for f in ledger if f.symbol == symbol):
            fx = pounds(f) if f.quantity > 0 else fx
            out += f.quantity * f.price * fx
        made -= max(out - paid.get(symbol, Decimal(0)), Decimal(0))
    return made - fees - sum(paid.values(), Decimal(0))


def _within_pot(
    root: Path, order: Order, settings: Settings, at_work: Callable[[], Mapping[str, Decimal]]
) -> None:
    """NO BORROWING (his 29 Dec): refuses a buy whose cost, at the dearer of its close and live
    price, with the cost of all held and working (at_work: book.working) on the three sides, passes
    the pot: the desk's one capital and its realised profit or loss. A figure that cannot be told
    refuses it, saying so."""
    if settings.pot is None:
        return
    lines = tuple(dict.fromkeys((*TRADED, order.line)))
    try:
        free = settings.pot + _booked(root, lines, _pounds(root, lines))
    except ValueError as unknown:  #: a rate not kept: never guessed
        raise Refused(f"{order.order_id}: the pot cannot be counted: {unknown}") from unknown
    free -= sum(at_work().values())
    dearer = replace(order, price=max(order.price, order.market or order.price))
    if (asks := cost(dearer, settings.fees)) > free:
        raise Refused(
            f"{order.order_id}: it costs {asks:.2f} pounds and {free:.2f} of the desk's pot is "
            "free of what every side holds or has working: the desk never borrows"
        )
