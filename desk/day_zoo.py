"""day_zoo - THE ZOO'S DAILY ROUND, A MACHINERY TEST, NOT EVIDENCE OF AN EDGE: a line a desk
rule buys that a zoo rule holds is first sold out of the zoo, then each zoo daily rule decides
on its lines, one share a buy, within the zoo's own pounds."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import replace
from datetime import date
from decimal import Decimal, localcontext
from pathlib import Path

from desk import book, intraday, strategy, trend
from desk.broker import Broker
from desk.day_parts import standing
from desk.day_send import _answer, _holders, _send, _sold_any, refusal
from desk.halt import Blocker
from desk.lines import POLLED_LINES, Line
from desk.orders import (
    ZOO_DAY,
    Order,
    Refused,
    Sale,
    Settings,
    cost,
    order_id_of,
    size,
    zoo_level,
)
from desk.store import Bar
from desk.strategy import Action, Decision

ZOO_DOWN = "zoo_down"  #: the strategy name of the stand-down's sales: a zoo order (orders.ZOO)


def _yields(
    root: Path,
    broker: Broker,
    settings: Settings,
    told: tuple[date, book.Tell | None],
    decided: Sequence[Decision],
    archive: Mapping[Line, Sequence[Bar]],
    sold: list[book.Sent],
) -> None:
    """THE ZOO AND THE INCUBATION YIELD (his 22 Nov; #2843): a line a desk rule buys today that a
    zoo or an incubating rule holds is first sold out of that side, its side's own shares alone
    (book.side), under its rule's id, intended, chained and added to the round's (sold)."""
    (day, tell), lines = told, {line.symbol: line for line in archive}
    held = book.positions(root)
    apart = {**_holders(root, book.Side.INC), **_holders(root, book.Side.ZOO)}
    desks = book.own(root, held, book.Side.DESK)  #: a line the desk holds: its buy is refused
    wanted = {
        d.symbol: d.day
        for d in decided
        if d.action is Action.BUY and d.symbol in apart and d.symbol not in desks
    }
    for symbol, on in wanted.items():  #: once a line, dated as the buy: the paper door's session
        holder = apart[symbol][0]
        zoo = order_id_of(Decision(holder, symbol, on, Action.SELL))
        if own := book.side(root, held, zoo).get(symbol):
            sale = Sale(zoo, lines[symbol], own, session=on)  #: its side's shares, not the desk's
            made = book.intend(root, zoo, (holder, symbol, on), archive[sale.line][-1])
            sent = _send(root, broker, sale, settings, tell, None, round_=sold)
            answer = _answer(root, day, sent)
            book.chain(root, made, answer)
            sold.append(answer)


def _stand_down(
    root: Path,
    broker: Broker,
    told: tuple[date, book.Tell | None],
    archive: Mapping[Line, Sequence[Bar]],
    sent: list[book.Sent],
) -> None:
    """THE ZOO STANDS DOWN (his Thu 10 Dec ruling, switch off): every share the zoo's own side still
    holds (book.side) is sold, once, through the one gate on the zoo's allowance, its stop cancelled
    with it; the zoo's book then reads flat and a later step finds nothing to send."""
    (day, tell), lines = told, {line.symbol: line for line in archive if archive[line]}
    held = book.positions(root)
    for symbol in sorted(_holders(root, book.Side.ZOO)):
        if symbol not in lines:
            continue
        bar = archive[lines[symbol]][-1]  #: dated its bar's session, as every daily order is
        zoo = order_id_of(Decision(ZOO_DOWN, symbol, bar.day, Action.SELL))
        if own := book.side(root, held, zoo).get(symbol):
            sale = Sale(zoo, lines[symbol], own, session=bar.day)  #: its side's, not the desk's
            made = book.intend(root, zoo, (ZOO_DOWN, symbol, bar.day), bar)
            answer = _answer(root, day, _send(root, broker, sale, ZOO_DAY, tell, None, round_=sent))
            book.chain(root, made, answer)
            sent.append(answer)


def _decided(
    root: Path, day: date, due: Mapping[str, Line], archive: Mapping[Line, Sequence[Bar]]
) -> Iterator[tuple[Decision, Line, Mapping[str, int]]]:
    """Each zoo daily rule's non-HOLD decision on each zoo line due today, with its line and the
    zoo's own shares (book.side): the one place the zoo's rules are asked."""
    lines = sorted({ln.symbol for ln in intraday.zoo_lines()} & due.keys())
    held, holders = book.positions(root), _holders(root, book.Side.ZOO)
    for name, rule in intraday.ZOO_DAILY.items():
        for symbol in lines:
            own = book.side(root, held, order_id_of(Decision(name, symbol, day, Action.HOLD)))
            line, (holder, opened) = due[symbol], holders.get(symbol, ("", None))
            with localcontext(strategy.ARITHMETIC):
                *_, d = strategy._run(name, rule(), symbol, archive[line], holder == name, opened)
            if d.action is not Action.HOLD:
                yield d, line, own


def _signals(
    root: Path,
    told: tuple[date, book.Tell | None],
    due: Mapping[str, Line],
    archive: Mapping[Line, Sequence[Bar]],
) -> None:
    """THE STOOD-DOWN ZOO SENDS HIM SIGNALS (his Thu 10 Dec 17:2x): its rules decide as before, no
    order goes; each buy or sell is told once (the message's name holds the day, rule, side, line)
    with its price, stop and rule, as a signal, never a trade. Nothing reaches the paper account."""
    (day, tell), seen = told, set()
    for d, line, _ in _decided(root, day, due, archive):
        bars = archive[line]
        price, side = bars[-1].close, d.action.name.lower()
        stop = zoo_level(line, price, bars) if d.action is Action.BUY else None
        name = f"zoo signal {day} {d.strategy} {side} {d.symbol}"
        if tell is not None and name not in seen:
            seen.add(name)
            tell(
                name,
                f"Zoo SIGNAL, not a trade: {side} {d.symbol} at {price}, stop "
                f"{'none' if stop is None else stop}, rule {d.strategy}",
            )


def _zoo(
    root: Path,
    broker: Broker,
    day: date,
    tell: book.Tell | None,
    due: Mapping[str, Line],
    archive: Mapping[Line, Sequence[Bar]],
    rates: Mapping[str, Decimal],
    sent: list[book.Sent],
) -> None:
    """THE ZOO'S DAILY ROUND, A MACHINERY TEST, NOT EVIDENCE OF AN EDGE (his 22 Nov ruling): after
    the desk's own orders, each zoo daily rule (intraday.ZOO_DAILY) decides on each zoo line due
    today, holding what it bought; a sale sells the zoo's own shares (book.side), a buy is one
    share, refused as the desk's are, through the one gate on the zoo's own allowance (ZOO_DAY,
    standing of the zoo alone). Each answer is added to the round's (sent), after the desk's,
    under the round's one cap (_send)."""
    by_symbol = {ln.symbol: bars for ln, bars in archive.items()}
    for d, line, own in _decided(root, day, due, archive):
        made = book.intend(root, order_id_of(d), (d.strategy, d.symbol, d.day), archive[line][-1])
        if d.action is Action.SELL:
            sale = Sale(order_id_of(d), line, own[d.symbol], session=d.day)  #: the zoo's alone
            answer = _send(root, broker, sale, ZOO_DAY, tell, None, round_=sent)
        elif no := trend.refusal(order_id_of(d), line, archive[line], by_symbol):
            answer = book.Sent(order_id_of(d), 0, *no)  #: his 26 Nov trend and market filters
        else:
            close = archive[line][-1].close, rates[line.currency]
            answer = _zoo_buy(root, broker, d, line, close, archive[line], day, tell, sent, rates)
        book.chain(root, made, answer)
        sent.append(_answer(root, day, answer))


def _zoo_full(root: Path, order: Order, rates: Mapping[str, Decimal]) -> str | None:
    """Why the zoo's total would pass its pounds with this order (each zoo line held, at the zoo's
    own newest buy's price, never the desk's, and the day's rate, and the order); None while within
    ZOO_DAY's capital. Each held line's facts come from the master (POLLED_LINES), a zoo holding
    it lacks refused by name, one whose currency has no rate today leaves the total uncounted:
    refused, never guessed."""
    zoo = book.side(root, book.positions(root), order.order_id)
    lines = {ln.symbol: ln for ln in (*intraday.zoo_lines(), *POLLED_LINES)}  #: master wins
    if unknown := ", ".join(sorted(set(zoo) - set(lines))):
        return f"{order.order_id}: the zoo's pounds cannot be counted, the master lacks {unknown}"
    if unrated := ", ".join(sorted({lines[s].currency for s in zoo} - set(rates))):
        return (
            f"{order.order_id}: the zoo's pounds cannot be counted, no rate in pounds for {unrated}"
        )
    zoos = (f for f in book.fills(root) if book.side_of(f.order_id) is book.Side.ZOO)
    last = {f.symbol: f.price for f in zoos if f.quantity > 0}
    spent = sum(
        (n * last[s] * rates[lines[s].currency] for s, n in zoo.items()),
        start=Decimal(0),
    ) + cost(order)
    if spent > ZOO_DAY.capital:
        return f"{order.order_id}: the zoo would hold {spent} pounds, over its {ZOO_DAY.capital}"
    return None


def _zoo_buy(
    root: Path,
    broker: Broker,
    d: Decision,
    line: Line,
    price: tuple[Decimal, Decimal],
    bars: Sequence[Bar],
    day: date,
    tell: book.Tell | None,
    round_: Sequence[book.Sent],
    rates: Mapping[str, Decimal],
) -> book.Sent:
    """A zoo rule's buy: one share, refused as the desk's own buy is, 'held already' read on the
    zoo's own side (zoo-own-side: a line the desk holds is bought beside it, each side's shares,
    holder and stop apart), sized on the zoo's side, within its pounds."""
    held, name = book.positions(root), order_id_of(d)
    mine = book.side(root, held, name)
    if no := refusal(root, name, line, mine):
        return book.Sent(name, 0, *no)
    if d.symbol in _sold_any(root, day):
        return book.Sent(
            name, 0, f"{name}: not sent, {d.symbol} was sold this morning", Blocker.HELD
        )
    try:
        level = zoo_level(line, price[0], bars)
        order = replace(size(d, line, *price, ZOO_DAY, mine, level=level), quantity=1)
        if full := _zoo_full(root, order, rates):
            raise Refused(full)
    except Refused as refused:
        return book.Sent(name, 0, str(refused), Blocker.GATE)
    return _send(root, broker, order, ZOO_DAY, tell, standing(root, day, True), round_=round_)
