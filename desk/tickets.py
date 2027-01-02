"""tickets - A JUDGED STRATEGY'S PAPER TICKET ON THE DESK'S OWN ROAD (RB-388): after the desk's own
orders each line wanted (ticket_answers) is bought, one share, and each no longer wanted, or
overheld (day_hold), is sold. No second road: the incubation's side and limits (incubation.buy:
MOST_OPEN lines open, 250 pounds each), every buyer's refusals, the one send, gate, halts, kill
switch, stop and ledger. An order's id is its session, strategy and line, so a day's ticket goes
once."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from datetime import date
from decimal import Decimal
from functools import cache, partial
from pathlib import Path

from desk import book, day_parts, incubation, trend
from desk import ticket_answers as answers
from desk.book_parts import add
from desk.broker import Broker, Pretend
from desk.day_hold import overheld
from desk.day_send import _answer, _holders, _send, refusal, sold_refusal
from desk.halt import Blocker
from desk.lines import Line
from desk.orders import (
    Aged,
    Leg,
    Refused,
    Sale,
    Settings,
    charges,
    order_id_of,
    pennies,
    traded_value,
)
from desk.risk import Exposure, Restart
from desk.store import Bar
from desk.strategy import Action, Decision
from desk.ticket_answers import BOARD_KEPT as BOARD_KEPT
from desk.ticket_answers import FRONT as FRONT
from desk.ticket_answers import JUDGED_AT as JUDGED_AT
from desk.ticket_answers import LAPSE as LAPSE
from desk.ticket_answers import NONE_HANDED as NONE_HANDED
from desk.ticket_answers import TICKETS_ON as TICKETS_ON
from desk.ticket_answers import TIERS as TIERS
from desk.ticket_answers import WIRING as WIRING
from desk.ticket_answers import WIRING_TEST as WIRING_TEST
from desk.ticket_answers import Handed as Handed
from desk.ticket_answers import Ticket as Ticket
from desk.ticket_answers import _closes as _closes
from desk.ticket_answers import _unready as _unready
from desk.ticket_answers import handed as handed
from desk.ticket_answers import is_wiring as is_wiring
from desk.ticket_answers import said as said

DOLLARS = "judged in dollars only"  #: said on a ticket until its London pound figure is asked
SENT_ON = "tickets_sent.csv"  #: each ticket's order that went to the send, and how it was judged
SENT_HEADER = ("order", "strategy", "tier", "judged", "currency")
SOLD_ON = "tickets_sold.csv"  #: each ticket line's sale, and why it was sold
SOLD_HEADER = ("order", "strategy", "why")
TICKET_SHARES = 1  #: a ticket's buy, whatever its tier, until the desk's size is ruled for a pass
_stopped = answers.stopped  #: the name lab.rehearse_buys asks it by


def _wants(given: Handed, name: str, symbol: str, day: date) -> bool:
    """Whether it still wants the line held: a close not LAPSE old, the same verdict since."""
    if given.day is None or given.day < (oldest := _closes(day)[-LAPSE]):
        return False
    return any(
        t.strategy == name
        and symbol in t.symbols
        and (t.late or given.day) >= oldest
        and given.newest.get(name, {}).get("verdict") == t.answer.get("verdict")
        for t in given.tickets
    )


def trade(
    root: Path,
    broker: Broker,
    told: tuple[date, book.Tell | None],
    due: Mapping[str, Line],
    archive: Mapping[Line, Sequence[Bar]],
    rates: Mapping[str, Decimal],
    sent: list[book.Sent],
    board: tuple[Handed | None, Settings, Mapping[str, Decimal] | None],
    market: Mapping[str, Sequence[Bar]] | None = None,
    aged: Mapping[str, Aged] | None = None,
) -> None:
    """THE JUDGED STRATEGIES' ROUND, PAPER ONLY, after every other: sales, then each line wanted
    and not held that is due. board: what was handed (None: unreadable), the room, live prices.
    aged: how old each live price is, for the gate; one read with none is refused there."""
    given, room, live = board
    if given is None:
        return
    _sell(root, broker, told, due, archive, sent, given)
    stop = answers.stopped(root, given, told[0], room)
    by_symbol = trend.by_symbol(archive, market)
    #: the desk's own buys' reckoning of a big fall (day_parts.restart), under the same room
    back = cache(partial(day_parts.restart, root, room, told[0], by_symbol))
    watch = partial(day_parts._watch, root, archive, rates)  #: the desk's own, asked at each buy
    pot = replace(incubation.SMALL, market_capital=room.capital)
    for one in given.tickets:
        unfit = answers.unlike(root, given, one, told[0])
        for symbol in one.symbols:
            own = Decision(FRONT + one.strategy, symbol, told[0], Action.BUY)
            holder = _holders(root, book.Side.INC).get(symbol, ("", None))[0]
            if symbol not in due or holder == own.strategy:
                continue
            line = due[symbol]
            bar = archive[line][-1]
            own = replace(own, day=bar.day)
            name = order_id_of(own)
            made = book.intend(root, name, (own.strategy, symbol, bar.day), bar)
            price = bar.close, rates[line.currency], (live or {}).get(symbol)
            no = stop or unfit
            no = no and (f"{name}: not sent, {no[0]}", no[1])
            no = no or refusal(root, name, line, book.positions(root), archive[line], by_symbol)
            no = no or sold_refusal(root, name, symbol, told[0], ("zoo", "inc", "desk"))
            args = root, broker, told, own, line, price, sent, archive[line], one, back, watch, pot
            old = (aged or {}).get(symbol)
            answer = book.Sent(name, 0, *no) if no else _buy(*args, old)
            book.chain(root, made, answer)
            sent.append(_answer(root, told[0], answer))


def _buy(
    root: Path,
    broker: Broker,
    told: tuple[date, book.Tell | None],
    own: Decision,
    line: Line,
    price: tuple[Decimal, Decimal, Decimal | None],
    round_: Sequence[book.Sent],
    bars: Sequence[Bar],
    one: Ticket,
    back: Callable[[], Restart | str | None],
    watch: Callable[[str], tuple[Exposure, Mapping[str, tuple[float, ...]]]],
    pot: Settings,
    aged: Aged | None,
) -> book.Sent:
    """One share, sized and refused as an incubating rule's buy, through the one send and its gate
    (a line of unknown trade is refused). Kept first, once an order, with its cost (SENT_ON).
    After a big fall it waits for his restart rule, as the desk's own buys do,
    and the gate is given all it is for theirs: the age of its live price (aged) or, with none
    read, of the close it is bought on; the pounds each market controls and the daily moves (watch).
    pot: an incubating rule's limits, the one-market cap alone a share of the desk's capital."""
    plain = replace(own, strategy=own.strategy.removeprefix(book.INC))  #: buy puts INC before it
    try:
        close = one.fills_at == answers.FILL_MOMENTS[1]
        if close and not isinstance(broker, Pretend):  #: desk.placing would send it at once
            name = order_id_of(own)
            why = f"{name}: not sent, this account cannot yet send an order for the close"
            return book.Sent(name, 0, why, Blocker.GATE)
        order = incubation.buy(root, plain, line, *price)
        order = replace(order, quantity=TICKET_SHARES, at_close=close)
        closed = day_parts.closed_age(line, bars[-1].day, told[0])
        order = replace(order, aged=closed if price[2] is None else aged)
    except Refused as refused:
        return book.Sent(order_id_of(own), 0, str(refused), Blocker.GATE)
    if isinstance(again := back(), str):
        why = f"{order.order_id}: no buy after a big fall, {again}"
        return book.Sent(order.order_id, 0, why, Blocker.GATE)
    kept = root / SENT_ON
    rows = kept.read_text(encoding="utf-8") if kept.exists() else ""  # bounded: a row an order
    if f"\n{order.order_id}," not in rows:
        cost = pennies(charges(line, Leg.BUY, TICKET_SHARES, price[0], price[1]).currency)
        add(kept, SENT_HEADER, [(order.order_id, one.strategy, one.tier, one.judged, cost)])
    stands = replace(incubation.standing(root, told[0]), restart=again)
    limits = stands, *watch(line.symbol), round_, traded_value(bars, price[1])
    return _send(root, broker, order, pot, told[1], *limits)


def _sell(
    root: Path,
    broker: Broker,
    told: tuple[date, book.Tell | None],
    due: Mapping[str, Line],
    archive: Mapping[Line, Sequence[Bar]],
    sent: list[book.Sent],
    given: Handed,
) -> None:
    """Each line held and no longer wanted (_wants), or overheld, is sold, its own shares alone;
    one bought today waits for the next session, its buy's id being today's."""
    for symbol, (holder, opened) in sorted(_holders(root, book.Side.INC).items()):
        name = holder.removeprefix(FRONT)
        if name == holder or symbol not in due or opened >= told[0]:
            continue
        old = overheld({symbol: (holder, opened)}, due, told[0])
        if not old and _wants(given, name, symbol, told[0]):
            continue
        line = due[symbol]
        bar = archive[line][-1]
        own = order_id_of(Decision(holder, symbol, bar.day, Action.SELL))
        shares = book.side(root, book.positions(root), own)[symbol]
        made = book.intend(root, own, (holder, symbol, bar.day), bar)
        sale = Sale(own, line, shares, session=bar.day)
        answer = _send(root, broker, sale, incubation.SMALL, told[1], None, round_=sent)
        book.chain(root, made, answer)
        sent.append(_answer(root, told[0], answer))
        kept = root / SOLD_ON
        rows = kept.read_text(encoding="utf-8") if kept.exists() else ""  # bounded: a row a sale
        if f"\n{own}," not in rows:
            why = "held ten trading days" if old else _why_sold(given, name, symbol, told[0])
            add(kept, SOLD_HEADER, [(own, name, why)])


def _why_sold(given: Handed, name: str, symbol: str, day: date) -> str:
    """In plain words why a line is no longer wanted, the first of the ways _wants fails."""
    if given.day is None:
        return "no tickets file"
    if given.day < _closes(day)[-LAPSE]:
        return f"the tickets file lapsed, decided on {given.day}"
    mine = [t for t in given.tickets if t.strategy == name and symbol in t.symbols]
    if not mine:
        return f"its ticket no longer names {symbol}"
    if mine[0].late is not None and mine[0].late < _closes(day)[-LAPSE]:
        return f"its own prices are late, its lines decided on {mine[0].late}"
    return "the board's newest verdict refused it"
