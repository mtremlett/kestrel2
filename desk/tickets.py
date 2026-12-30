"""tickets - A JUDGED STRATEGY'S PAPER TICKET ON THE DESK'S OWN ROAD (RB-388): what the strategies
the board passed, or put on paper trial, want held is read from one file in the desk's root, which
lab.judge_handoff alone writes (the desk never reads lab/). After the desk's own orders each line
wanted is bought, one share, and each line no longer wanted, or overheld (day_hold), is sold.

It is one more source of intended orders and no second road: the incubation's side of the book and
its limits (incubation.buy: at most two lines open, 250 pounds each), every buyer's refusals
(day_send.refusal), the one send, the gate, the halts, the kill switch, the stop and the ledger. An
order's id is its session, strategy and line, so one day's ticket goes once whatever dies."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from desk import book, day_parts, incubation, trend, venues
from desk.book_parts import add
from desk.broker import Broker
from desk.day_hold import overheld
from desk.day_send import _answer, _holders, _send, refusal, sold_refusal
from desk.halt import Blocked, Blocker, note
from desk.lines import TRADED, Line
from desk.orders import Leg, Refused, Sale, Settings, charges, order_id_of, pennies, traded_value
from desk.risk import fall_limit, loss_limit
from desk.store import Bar
from desk.strategy import Action, Decision

TICKETS_ON = "TICKETS.json"  #: in the desk's root beside INCUBATE; without it nothing is wanted
BOARD_KEPT = Path("judge", "rungs.jsonl")  #: the board's kept answers, beside the desk's root
FRONT = f"{book.INC}board "  #: the front of a judged strategy's name on every order of its own
SENT_ON = "tickets_sent.csv"  #: each ticket's order that went to the send, and how it was judged
SENT_HEADER = ("order", "strategy", "tier", "judged", "currency")
SOLD_ON = "tickets_sold.csv"  #: each ticket line's sale, and why it was sold
SOLD_HEADER = ("order", "strategy", "why")
DOLLARS = "judged in dollars only"  #: said on a ticket until its London pound figure is asked
TIERS = ("passed", "paper trial", "top five")
JUDGED_AT = "US"  #: the board decides on its United States funds' closes
LAPSE = 5  #: sessions after which a file no one wrote again gives no strategy its standing
FILL_MOMENTS = ("next open", "close")  #: the moments a strategy buys at that the desk can meet
TICKET_SHARES = 1  #: a ticket's buy, whatever its tier, until the desk's size is ruled for a pass


@dataclass(frozen=True)
class Ticket:
    """What one strategy holds at the close it was decided on, and the answer that allows it."""

    strategy: str  #: as an order's id carries it: no hyphen
    tier: str
    symbols: tuple[str, ...]
    answer: Mapping[str, object]  #: the board's newest answer when the ticket was made
    judged: str  #: what the strategy's figures were judged in (DOLLARS)
    #: the close its lines were decided on, where its own prices were late at the file's: what it
    #: holds is kept until that close lapses, and nothing is bought
    late: date | None = None
    fills_at: str = FILL_MOMENTS[0]  #: when its strategy buys: "close" or "next open" (the default)


@dataclass(frozen=True)
class Handed:
    """The file as read: the close it was decided on (None: no file), its tickets, and each named
    strategy's newest answer as the board keeps it now."""

    day: date | None
    tickets: tuple[Ticket, ...]
    newest: Mapping[str, Mapping[str, object]]
    no_buys: str = ""  #: why its lines were handed over for the sales alone; "" when tickets


NONE_HANDED = Handed(None, (), {})


def said(strategy: str) -> str:
    """A strategy's name as an order's id carries it, read back by its hyphens."""
    return strategy.replace("-", " ")


def _ticket(row: Mapping[str, object]) -> Ticket:
    """One strategy's row, refused unless each part of it is what a ticket needs."""
    name, tier, symbols, answer = (row[k] for k in ("strategy", "tier", "symbols", "answer"))
    if not isinstance(name, str) or not name.strip() or tier not in TIERS:
        raise ValueError(f"{name!r} on {tier!r} is no ticket")
    if not isinstance(symbols, list) or not isinstance(answer, dict):
        raise TypeError(f"{name!r} names no list of lines or no answer")
    if any(not isinstance(s, str) or not s or "-" in s for s in symbols):
        raise ValueError(f"{name!r} names a line by {symbols}")
    if not isinstance(judged := row["judged"], str) or not judged:
        raise ValueError(f"{name!r} does not say what it was judged in")
    late = None if "late" not in row else date.fromisoformat(str(row["late"]))
    if (fills := row.get("fills_at", FILL_MOMENTS[0])) not in FILL_MOMENTS:
        raise ValueError(f"{name!r} fills at {fills!r}, which the desk cannot meet")
    return Ticket(
        said(name), str(tier), tuple(dict.fromkeys(symbols)), answer, judged, late, str(fills)
    )


def _newest(root: Path, names: set[str]) -> dict[str, Mapping[str, object]]:
    """The last answer the board kept of each named strategy, read as this round begins."""
    path, out = root.parent / BOARD_KEPT, dict[str, Mapping[str, object]]()
    if path.exists():
        with path.open(encoding="utf-8") as rows:
            for row in map(json.loads, rows):
                if (name := said(row["strategy"])) in names:
                    out[name] = row
    return out


def handed(root: Path) -> Handed:
    """The tickets file, whole or refused by name (ValueError); none there wants nothing held."""
    path = root / TICKETS_ON
    if not path.exists():
        return NONE_HANDED
    try:
        kept = json.loads(path.read_text(encoding="utf-8"))  # bounded: a row a strategy with one
        made = tuple(_ticket(row) for row in kept["tickets"])
        names = Counter(t.strategy for t in made)
        if twice := [name for name, n in names.items() if n > 1]:
            raise ValueError(f"{twice} named twice")
        if not isinstance(no_buys := kept.get("no_buys", ""), str):
            raise TypeError(f"no buys, for {no_buys!r}")
        return Handed(date.fromisoformat(kept["day"]), made, _newest(root, set(names)), no_buys)
    except (KeyError, TypeError, ValueError) as wrong:
        raise ValueError(f"{path}: {wrong!r}") from wrong


def _closes(day: date) -> tuple[date, ...]:
    """The board's sessions before the day, over the last month."""
    return venues.sessions(JUDGED_AT, day - timedelta(days=30), day - timedelta(days=1))


def _wants(given: Handed, name: str, symbol: str, day: date) -> bool:
    """Whether the strategy still stands and wants the line held: decided at a close not LAPSE
    sessions old, its verdict since then the same."""
    if given.day is None or given.day < (oldest := _closes(day)[-LAPSE]):
        return False
    return any(
        t.strategy == name
        and symbol in t.symbols
        and (t.late or given.day) >= oldest
        and given.newest.get(name, {}).get("verdict") == t.answer.get("verdict")
        for t in given.tickets
    )


def _unready(root: Path, day: date) -> str | None:
    """Why the pre-flight lets nothing be bought: today's newest is a NO-GO, or none answered."""
    from desk.command import PREFLIGHTS  # the one home of its name; command imports the day

    path = root / PREFLIGHTS
    rows = path.read_text(encoding="utf-8").splitlines() if path.exists() else []  # bounded: a day
    head = f"PREFLIGHT {day:%a %d %b}: "
    if not rows or not rows[-1].startswith(head):
        return "no pre-flight has answered today"
    return "the pre-flight is NO-GO" if rows[-1].removeprefix(head).startswith("NO-GO") else None


def _unpriced(root: Path, day: date) -> str | None:
    """Why the tickets' loss cannot be judged (RB-1005): this week's newest record has no whole
    profit and no figure for the tickets' side, so the desk's own figure must not stand for it."""
    week = day.isocalendar()[:2]
    kept = [r for r in day_parts.records(root) if r.day < day and r.day.isocalendar()[:2] == week]
    if kept and kept[-1].profit is None and kept[-1].inc is None:
        return f"the record of {kept[-1].day} has no profit for the tickets' side"
    return None


def _stopped(root: Path, given: Handed, day: date, room: Settings) -> tuple[str, Blocker] | None:
    """Why no ticket is bought at all this round, beside what the send path itself refuses."""
    if given.day != (last := _closes(day)[-1]):
        words = f"its ticket was decided on the close of {given.day}, the last is {last}"
        return words, Blocker.UNREAD
    if given.no_buys:
        return f"no ticket was made for it, {given.no_buys}", Blocker.GATE
    stands = day_parts.standing(root, day)  #: the desk's own loss stops these as it stops its buys
    why = _unready(root, day) or _unpriced(root, day)
    why = why or loss_limit(stands, room.capital, room.day_loss, room.week_loss)
    why = why or fall_limit(stands, room.capital, room.peak_fall)
    return (why, Blocker.GATE) if why else None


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
) -> None:
    """THE JUDGED STRATEGIES' ROUND, PAPER ONLY, after every other: the sales first, then each
    line wanted and not held, on the lines due today. board: what was handed (None: a file that
    could not be read, so nothing is sold or bought), the desk's room, the live prices. Each
    answer is intended, chained and added to the round's (sent), under the round's one cap."""
    given, room, live = board
    if given is None:
        return
    _sell(root, broker, told, due, archive, sent, given)
    stop = _stopped(root, given, told[0], room)
    by_symbol, traded = trend.by_symbol(archive, market), {line.symbol for line in TRADED}
    for one in given.tickets:
        for symbol in one.symbols:
            own = Decision(FRONT + one.strategy, symbol, told[0], Action.BUY)
            if symbol not in traded:
                name = order_id_of(own)
                words = f"{name}: not sent, {symbol} is not a line the desk trades"
                note(root, told[0], [Blocked(name, Blocker.GATE, 0, words)])
            holder = _holders(root, book.Side.INC).get(symbol, ("", None))[0]
            if symbol not in due or holder == own.strategy:
                continue
            line = due[symbol]
            bar = archive[line][-1]
            own = replace(own, day=bar.day)
            name = order_id_of(own)
            made = book.intend(root, name, (own.strategy, symbol, bar.day), bar)
            price = bar.close, rates[line.currency], (live or {}).get(symbol)
            no = stop or _unlike(given, one)
            no = no and (f"{name}: not sent, {no[0]}", no[1])
            no = no or refusal(root, name, line, book.positions(root), archive[line], by_symbol)
            no = no or sold_refusal(root, name, symbol, told[0], ("zoo", "inc", "desk"))
            args = root, broker, told, own, line, price, sent, archive[line], one
            answer = book.Sent(name, 0, *no) if no else _buy(*args)
            book.chain(root, made, answer)
            sent.append(_answer(root, told[0], answer))


def _said(answer: Mapping[str, Any]) -> tuple[object, ...]:
    """An answer's verdict, ladder, card's row and rungs passed or not: not its day or figures."""
    rungs = {name: kept[0] for name, kept in answer.get("rungs", {}).items()}
    return answer.get("verdict"), answer.get("ladder"), answer.get("row"), rungs


def _unlike(given: Handed, one: Ticket) -> tuple[str, Blocker] | None:
    """Why a strategy's ticket buys nothing: its own prices were late when it was made, or the board
    has since answered it otherwise, or keeps no answer."""
    if one.fills_at != FILL_MOMENTS[0]:
        words = f"it buys at the {one.fills_at}, and the desk cannot yet buy at the close"
        return words, Blocker.GATE
    if one.late is not None:
        return f"its own prices were late, its lines are those of {one.late}", Blocker.UNREAD
    if (new := given.newest.get(one.strategy)) and _said(new) == _said(one.answer):
        return None
    return "its newest answer is not the one its ticket was made on", Blocker.GATE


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
) -> book.Sent:
    """One share, sized and refused as an incubating rule's buy is, through the one send, its gate
    told what the line trades: a line whose trade is not known is refused. Kept before it goes, once
    an order, with what it was judged in and its currency cost in pounds (SENT_ON)."""
    plain = replace(own, strategy=own.strategy.removeprefix(book.INC))  #: buy puts INC before it
    try:
        order = replace(incubation.buy(root, plain, line, *price), quantity=TICKET_SHARES)
    except Refused as refused:
        return book.Sent(order_id_of(own), 0, str(refused), Blocker.GATE)
    kept = root / SENT_ON
    rows = kept.read_text(encoding="utf-8") if kept.exists() else ""  # bounded: a row an order
    if f"\n{order.order_id}," not in rows:
        cost = pennies(charges(line, Leg.BUY, TICKET_SHARES, price[0], price[1]).currency)
        add(kept, SENT_HEADER, [(order.order_id, one.strategy, one.tier, one.judged, cost)])
    limits = incubation.standing(root, told[0]), None, None, round_, traded_value(bars, price[1])
    return _send(root, broker, order, incubation.SMALL, told[1], *limits)


def _sell(
    root: Path,
    broker: Broker,
    told: tuple[date, book.Tell | None],
    due: Mapping[str, Line],
    archive: Mapping[Line, Sequence[Bar]],
    sent: list[book.Sent],
    given: Handed,
) -> None:
    """Each line a judged strategy holds and no longer wants (_wants), or has held as long as the
    desk's own may be (overheld), is sold, its own shares alone; one bought today waits for the
    next session, its buy's id being today's."""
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
