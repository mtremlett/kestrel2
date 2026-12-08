"""day_round - THE ROUND'S PARTS BESIDE ITS ORDERS: buying halted after a stop that gapped, the
strangers sold first, the lines the desk's own rules decide on, one rule's buy sized and sent,
and the rounds apart (the zoo's, the INCUBATE rules'); desk.day gives them to its callers."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from desk import book, halt, incubation
from desk.broker import Broker
from desk.day_parts import records, standing
from desk.day_send import _answer, _send, _sold, refusal
from desk.day_zoo import _zoo
from desk.halt import Blocker
from desk.lines import LINES, TRADED, Line
from desk.orders import (
    Order,
    Refused,
    Sale,
    Settings,
    expected_gain,
    gapped,
    order_id_of,
    size,
    stop_under,
    strategy_of,
    thin,
    traded_value,
)
from desk.risk import Exposure
from desk.store import Bar
from desk.strategy import Decision


def _desks(due: Mapping[str, Line]) -> dict[str, Line]:
    """The lines due today the desk's own rules decide on: all but those the master trades beyond
    the desk's own lines (lines.TRADED), which the zoo's rules alone trade (_zoo)."""
    zoos = {x.symbol for x in TRADED} - {x.symbol for x in LINES}
    return {symbol: line for symbol, line in due.items() if symbol not in zoos}


def _apart(
    zoo: bool,
    incubating: Sequence[incubation.Incubated],
    root: Path,
    broker: Broker,
    told: tuple[date, book.Tell | None],
    due: Mapping[str, Line],
    archive: Mapping[Line, Sequence[Bar]],
    rates: Mapping[str, Decimal],
    sent: list[book.Sent],
) -> None:
    """The rounds that stand apart from the desk's, after its own orders: the zoo's if its switch
    is on (_zoo), then each INCUBATE rule handed, on its own book line (incubation.trade)."""
    if zoo:
        _zoo(root, broker, *told, due, archive, rates, sent)
    incubation.trade(root, broker, told, due, archive, rates, sent, incubating)


def _stand_down(
    root: Path,
    archive: Mapping[Line, Sequence[Bar]],
    broker: Broker,
    settings: Settings,
    tell: book.Tell | None,
) -> None:
    """STP-10: a stop that sold, since the last record, at a loss past GAP_LOSS of the capital
    (orders.gapped) halts buying, once for each such sale, until he lifts it. The loss is read
    from the stop's fill against its buy's price, in the pounds of the buy's day."""
    book.collect(root, broker, archive, settings, tell)  #: the stops the open sold, judged as read
    lines, fills = {line.symbol: line for line in archive}, book.fills(root)
    buys, since = (
        {f.order_id: f for f in fills if f.quantity > 0},
        kept[-1].day if (kept := records(root)) else date.min,
    )
    for sale in fills:
        buy = buys.get(sale.order_id.removesuffix("-stop"))
        if sale.quantity >= 0 or sale.day <= since or buy is None or sale.symbol not in lines:
            continue
        line = lines[sale.symbol]
        priced = Order(
            buy.order_id,
            line,
            -sale.quantity,
            buy.price,
            book.rate(root, line.currency, buy.day),
            stop_under(line, buy.price),
        )
        why = f"{sale.order_id}: the stop sold at {sale.price}, a gap past the loss limit"
        if gapped(priced, sale.price, settings) and why not in {h.why for h in halt.kept(root)}:
            halt.stop(root, broker, datetime.now(UTC), why, by="gap")
            if tell:
                tell(f"gap {sale.order_id}", f"{why}. Buying is halted until he lifts it.")


def _strangers(
    root: Path,
    archive: Mapping[Line, Sequence[Bar]],
    broker: Broker,
    settings: Settings,
    day: date,
    tell: book.Tell | None,
    sold: list[book.Sent],
) -> None:
    """THE POSITIONS THE DESK DID NOT MAKE (TRD-06): each is named (told, and on the morning's
    list when it cannot be sold), booked at its line's last close, sold at the market as the
    round's first sales, under its one cap, their answers added to sold. A name in no line of
    the desk's is left for a hand."""
    lines, found = {line.symbol: line for line in archive}, dict(book.strangers(root, broker))
    listed = halt.morning(root, day).values() if halt.stopped(root, day) is not None else ()
    old = [b.order_id for blocked in listed for b in blocked if "-stranger-" in b.order_id]
    idle = [b.order_id for blocked in listed for b in blocked if "not reached" in b.reason]
    halt.note(root, day, (), idle + [i for i in old if i.split("-stranger-")[1] not in found])
    for name, shares in found.items():
        tell and tell("stranger", f"{name}: {shares} shares the desk did not buy; selling them")
        if (line := lines.get(name)) and archive[line]:
            book.adopt(root, line, shares, archive[line][-1].close, day)
        else:
            why = f"{name}: {shares} shares the desk did not buy, in no line it has bars for"
            halt.note(
                root, day, [halt.Blocked(f"{day:%Y%m%d}-stranger-{name}", Blocker.BOOK, 0, why)]
            )
    mine = [f for f in book.fills(root) if strategy_of(f.order_id) == "stranger"]
    for name in sorted({f.symbol for f in mine} & lines.keys()):  #: those a sale left whole too
        if (shares := sum(f.quantity for f in mine if f.symbol == name)) > 0:
            sale = Sale(f"{day:%Y%m%d}-stranger-{name}", lines[name], shares, session=day)
            made = book.intend(root, sale.order_id, ("stranger", name, day), archive[sale.line][-1])
            answer = _send(root, broker, sale, settings, tell, None, round_=sold)
            sold.append(_answer(root, day, answer))
            book.chain(root, made, answer)


def _buy(
    root: Path,
    broker: Broker,
    d: Decision,
    line: Line,
    price: tuple[Decimal, Decimal],
    settings: Settings,
    day: date,
    tell: book.Tell | None,
    watch: Callable[[str], tuple[Exposure, dict[str, tuple[float, ...]]]] | None = None,
    bars: Sequence[Bar] = (),
    round_: Sequence[book.Sent] = (),
    market: Decimal | None = None,
) -> book.Sent:
    """One rule's buy, sized on its own side's holdings (book.side, as the send gates it) at the
    line's last close and the day's rate, and its live price (market). Not bought, and said so: a
    line held or sold this morning, or one no ISA can hold or no retail customer may buy."""
    now, name = book.positions(root), order_id_of(d)
    if no := refusal(root, name, line, now):
        return book.Sent(name, 0, *no)
    if d.symbol in _sold(root, day, False):
        return book.Sent(
            name, 0, f"{name}: not sent, {d.symbol} was sold this morning", Blocker.HELD
        )
    try:
        mine = book.side(root, now, name)
        order = size(d, line, *price, settings, mine, market, traded_value(bars, price[1]))
    except Refused as refused:  #: the gate's answer, kept with the day's others
        return book.Sent(name, 0, str(refused), Blocker.GATE)
    if tell and thin(order, expected_gain(bars, order)):  #: TRD-10: flagged, never skipped
        tell(f"thin {name}", f"THIN: {name} expects under twice its round-trip cost; sent anyway.")
    looked = watch and watch(d.symbol)
    pounds, moves = looked or (None, None)
    return _send(root, broker, order, settings, tell, standing(root, day), pounds, moves, round_)
