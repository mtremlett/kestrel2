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
from desk.day_send import _answer, _holders, _send, _sold_any, refusal
from desk.halt import Blocker
from desk.lines import Line
from desk.orders import (
    ZOO,
    ZOO_DAY,
    Order,
    Refused,
    Sale,
    Settings,
    cost,
    order_id_of,
    size,
)
from desk.store import Bar
from desk.strategy import Action, Decision

ZOO_ATRS, ATR_DAYS = (
    Decimal(2),
    14,
)  #: a zoo rule that declares no stop rests 2 ATR(14) under its price


def zoo_level(bars: Sequence[Bar]) -> Decimal | None:
    """THE ZOO RULE'S OWN STOP (his 3 Dec: ATR, not a blind 10%): 2 ATR(14) of the line's bars
    under the last close, the ATR the mean true range of the last 14; None while the bars are
    too few or the level not between zero and the close (a flat line has no ATR).
    Only the zoo's path asks (SimCity's money path never runs it); `size` keeps the 10%
    (orders.stop_under) as the floor, so it only tightens."""
    if len(bars) <= ATR_DAYS:
        return None
    ranges = [
        max(b.high - b.low, abs(b.high - a.close), abs(b.low - a.close))
        for a, b in zip(bars[-ATR_DAYS - 1 : -1], bars[-ATR_DAYS:], strict=True)
    ]
    level = bars[-1].close - ZOO_ATRS * sum(ranges, Decimal(0)) / ATR_DAYS
    return level if 0 < level < bars[-1].close else None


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
    zoo or an incubating rule holds is first sold out of that side, under its rule's id, intended,
    chained and added to the round's (sold)."""
    (day, tell), lines = told, {line.symbol: line for line in archive}
    held, holders = book.positions(root), _holders(root)
    wanted = {d.symbol: d.day for d in decided if d.action is Action.BUY and d.symbol in held}
    for symbol, on in wanted.items():  #: once a line, dated as the buy: the paper door's session
        if (holder := holders.get(symbol, "")).startswith((ZOO, book.INC)):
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
    by_symbol = {ln.symbol: bars for ln, bars in archive.items()}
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
            elif no := trend.refusal(order_id_of(d), line, archive[line], by_symbol):
                answer = book.Sent(order_id_of(d), 0, *no)  #: his 26 Nov trend and market filters
            else:
                close = archive[line][-1].close, rates[line.currency]
                answer = _zoo_buy(
                    root, broker, d, line, close, day, tell, sent, rates, archive[line]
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
    bars: Sequence[Bar],
) -> book.Sent:
    """A zoo rule's buy: one share, refused as the desk's own buy is (a line the desk holds stays
    refused: the zoo's sale would sell its shares), sized on the zoo's side, within its pounds,
    its stop 2 ATR under it (zoo_level)."""
    held, name = book.positions(root), order_id_of(d)
    mine = book.side(root, held, name)
    if no := refusal(root, name, line, held):
        return book.Sent(name, 0, *no)
    if d.symbol in _sold_any(root, day):
        return book.Sent(
            name, 0, f"{name}: not sent, {d.symbol} was sold this morning", Blocker.HELD
        )
    try:
        order = replace(size(d, line, *price, ZOO_DAY, mine, level=zoo_level(bars)), quantity=1)
        if full := _zoo_full(root, order, rates):
            raise Refused(full)
    except Refused as refused:
        return book.Sent(name, 0, str(refused), Blocker.GATE)
    return _send(root, broker, order, ZOO_DAY, tell, standing(root, day, True), round_=round_)
