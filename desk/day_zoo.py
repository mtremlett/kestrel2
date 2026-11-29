"""day_zoo - THE ZOO'S DAILY ROUND, A MACHINERY TEST, NOT EVIDENCE OF AN EDGE: a line a desk
rule buys that a zoo rule holds is first sold out of the zoo, then each zoo daily rule decides
on its lines, one share a buy, within the zoo's own pounds."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import date
from decimal import Decimal, localcontext
from pathlib import Path

from desk import book, intraday, strategy, trend
from desk.broker import Broker
from desk.day_parts import standing
from desk.day_send import _answer, _holders, _send, _sold, refusal
from desk.halt import Blocker
from desk.lines import Line
from desk.orders import ZOO, ZOO_DAY, Order, Refused, Sale, Settings, cost, order_id_of, size
from desk.store import Bar
from desk.strategy import Action, Decision


def _yields(
    root: Path,
    broker: Broker,
    settings: Settings,
    told: tuple[date, book.Tell | None],
    decided: Sequence[Decision],
    archive: Mapping[Line, Sequence[Bar]],
    sold: list[book.Sent],
) -> None:
    """THE ZOO YIELDS (his 22 Nov): a line a desk rule buys today that a zoo rule holds is first
    sold out of the zoo, under its rule's id, intended, chained and added to the round's (sold)."""
    (day, tell), lines = told, {line.symbol: line for line in archive}
    held, holders = book.positions(root), _holders(root)
    wanted = {d.symbol: d.day for d in decided if d.action is Action.BUY and d.symbol in held}
    for symbol, on in wanted.items():  #: once a line, dated as the buy: the paper door's session
        if (holder := holders.get(symbol, "")).startswith(ZOO):
            zoo = order_id_of(Decision(holder, symbol, on, Action.SELL))
            sale = Sale(zoo, lines[symbol], held[symbol], session=on)
            made = book.intend(root, zoo, (holder, symbol, on), archive[sale.line][-1])
            sent = _send(root, broker, sale, settings, tell, None, round_=sold)
            answer = _answer(root, day, sent)
            book.chain(root, made, answer)
            sold.append(answer)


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
    today, holding what it bought; a sale sells it, a buy is one share, refused as the desk's are,
    through the one gate on the zoo's own allowance (ZOO_DAY, standing of the zoo alone). Each
    answer is added to the round's (sent), after the desk's, under the round's one cap (_send)."""
    lines = sorted({ln.symbol for ln in intraday.zoo_lines()} & due.keys())
    held, holders = book.positions(root), _holders(root)
    opened = {f.symbol: f.day for f in book.fills(root) if f.quantity > 0}
    for name, rule in intraday.ZOO_DAILY.items():
        for symbol in lines:
            line, last = due[symbol], symbol in held and holders.get(symbol) == name
            with localcontext(strategy.ARITHMETIC):
                *_, d = strategy._run(name, rule(), symbol, archive[line], last, opened.get(symbol))
            if d.action is Action.HOLD:
                continue
            made = book.intend(
                root, order_id_of(d), (d.strategy, d.symbol, d.day), archive[line][-1]
            )
            if d.action is Action.SELL:
                sale = Sale(order_id_of(d), line, held[symbol], session=d.day)
                answer = _send(root, broker, sale, ZOO_DAY, tell, None, round_=sent)
            else:
                close = archive[line][-1].close, rates[line.currency]
                answer = _zoo_buy(
                    root,
                    broker,
                    d,
                    line,
                    close,
                    day,
                    tell,
                    sent,
                    rates,
                    archive[line],
                    trend.index_bars(archive, line.venue),
                )
            book.chain(root, made, answer)
            sent.append(_answer(root, day, answer))


def _zoo_full(root: Path, order: Order, rates: Mapping[str, Decimal]) -> str | None:
    """Why the zoo's total would pass its pounds with this order (each zoo line held, at its last
    buy's price and the day's rate, and the order); None while within ZOO_DAY's capital."""
    zoo = book.side(root, book.positions(root), order.order_id)
    lines = {ln.symbol: ln for ln in intraday.zoo_lines()}
    last = {f.symbol: f.price for f in book.fills(root) if f.quantity > 0}
    spent = sum(
        (n * last[s] * rates[lines[s].currency] for s, n in zoo.items() if s in lines),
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
    day: date,
    tell: book.Tell | None,
    round_: Sequence[book.Sent],
    rates: Mapping[str, Decimal],
    bars: Sequence[Bar] = (),
    index: Sequence[Bar] = (),
) -> book.Sent:
    """A zoo rule's buy: one share, refused as the desk's own buy is (a line the desk holds stays
    refused: the zoo's sale would sell its shares), sized on the zoo's side, within its pounds."""
    held, name = book.positions(root), order_id_of(d)
    mine = book.side(root, held, name)
    if no := refusal(root, name, line, held, bars, index):
        return book.Sent(name, 0, *no)
    if d.symbol in _sold(root, day, True) | _sold(root, day, False):
        return book.Sent(
            name, 0, f"{name}: not sent, {d.symbol} was sold this morning", Blocker.HELD
        )
    try:
        order = replace(size(d, line, *price, ZOO_DAY, mine), quantity=1)
        if full := _zoo_full(root, order, rates):
            raise Refused(full)
    except Refused as refused:
        return book.Sent(name, 0, str(refused), Blocker.GATE)
    return _send(root, broker, order, ZOO_DAY, tell, standing(root, day, True), round_=round_)
