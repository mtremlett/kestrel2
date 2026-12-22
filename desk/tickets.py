"""tickets - A JUDGED STRATEGY'S PAPER TICKET ON THE DESK'S OWN ROAD (RB-388): what the strategies
the board passed, or put on paper trial, want held is read from one file in the desk's root, which
lab.judge_handoff alone writes (the desk never reads lab/). After the desk's own orders each line
wanted is bought, one share, and each line no longer wanted is sold.

It is one more source of intended orders and no second road: the incubation's side of the book and
its limits (incubation.buy: at most two lines open, 250 pounds each), every buyer's refusals
(day_send.refusal), the one send, the gate, the halts, the kill switch, the stop and the ledger. An
order's id is its session, strategy and line, so one day's ticket goes once whatever dies.

A ticket with terms of its own (`Own`: a faithful card's) names when its card buys and its part of
the capital in each line. A fill this round cannot make, a line with no part and a part that does
not pay for one share are each refused by name, never bought at another time or size."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from desk import book, day_parts, incubation, trend, venues
from desk.book_parts import add
from desk.broker import Broker
from desk.day_send import _answer, _holders, _send, refusal, sold_refusal
from desk.halt import Blocked, Blocker, note
from desk.lines import TRADED, Line
from desk.orders import Refused, Sale, Settings, order_id_of, size, traded_value
from desk.risk import fall_limit, loss_limit
from desk.store import Bar
from desk.strategy import Action, Decision

TICKETS_ON = "TICKETS.json"  #: in the desk's root beside INCUBATE; without it nothing is wanted
BOARD_KEPT = Path("judge", "rungs.jsonl")  #: the board's kept answers, beside the desk's root
FRONT = f"{book.INC}board "  #: the front of a judged strategy's name on every order of its own
SENT_ON = "tickets_sent.csv"  #: each ticket's order that went to the send, and how it was judged
SENT_HEADER = ("order", "strategy", "tier", "judged")
DOLLARS = "judged in dollars only"  #: said on a ticket until its London pound figure is asked
TIERS = ("passed", "paper trial", "top five")
JUDGED_AT = "US"  #: the board decides on its United States funds' closes
LAPSE = 5  #: sessions after which a file no one wrote again gives no strategy its standing
TICKET_SHARES = 1  #: a ticket's buy, whatever its tier, until the desk's size is ruled for a pass
#: when a card buys, and why the round after London opens cannot ("" where it can)
BUYS_AT = {
    "next_open": "",
    "next_close": "its card buys at the next close, and this round at the open",
    "same_close": "its card buys at the close it was decided on, which is gone",
}


@dataclass(frozen=True)
class Own:
    """A ticket's own terms: when its card buys, and each line's part of the capital."""

    fill: str  #: of BUYS_AT; "" with no part at all: its prices were late, so nothing is bought
    parts: Mapping[str, Decimal]


@dataclass(frozen=True)
class Ticket:
    """What one strategy holds at the close it was decided on, and the answer that allows it."""

    strategy: str  #: as an order's id carries it: no hyphen
    tier: str
    symbols: tuple[str, ...]
    answer: Mapping[str, object]  #: the board's newest answer when the ticket was made
    judged: str  #: what the strategy's figures were judged in (DOLLARS)
    own: Own | None = None  #: a card's own terms; None: the desk's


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


def _own(row: Mapping[str, object]) -> Own | None:
    """A row's own terms, refused unless its fill is known and each part one of the capital."""
    if "own" not in row:
        return None
    if not isinstance(own := row["own"], dict) or not isinstance(own["parts"], dict):
        raise TypeError(f"{row['strategy']!r} names terms of its own that are none")
    parts = {line: Decimal(part) for line, part in own["parts"].items()}
    if (own["fill"] or parts) and own["fill"] not in BUYS_AT:
        raise ValueError(f"{row['strategy']!r} buys at {own['fill']!r}, none of {tuple(BUYS_AT)}")
    if any(not part.is_finite() or part <= 0 for part in parts.values()):
        raise ValueError(f"{row['strategy']!r} asks no part of the capital by {own['parts']}")
    return Own(own["fill"], parts)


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
    lines = tuple(dict.fromkeys(symbols))
    return Ticket(said(name), str(tier), lines, answer, judged, _own(row))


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
    except (KeyError, TypeError, ValueError, ArithmeticError) as wrong:
        raise ValueError(f"{path}: {wrong!r}") from wrong


def _closes(day: date) -> tuple[date, ...]:
    """The board's sessions before the day, over the last month."""
    return venues.sessions(JUDGED_AT, day - timedelta(days=30), day - timedelta(days=1))


def _wants(given: Handed, name: str, symbol: str, day: date) -> bool:
    """Whether the strategy still stands and wants the line held: in a file not LAPSE sessions
    old, its verdict since then the same."""
    if given.day is None or given.day < _closes(day)[-LAPSE]:
        return False
    return any(
        t.strategy == name
        and symbol in t.symbols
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


def _stopped(root: Path, given: Handed, day: date, room: Settings) -> tuple[str, Blocker] | None:
    """Why no ticket is bought at all this round, beside what the send path itself refuses."""
    if given.day != (last := _closes(day)[-1]):
        words = f"its ticket was decided on the close of {given.day}, the last is {last}"
        return words, Blocker.UNREAD
    if given.no_buys:
        return f"no ticket was made for it, {given.no_buys}", Blocker.GATE
    stands = day_parts.standing(root, day)  #: the desk's own loss stops these as it stops its buys
    why = _unready(root, day) or loss_limit(stands, room.capital, room.day_loss, room.week_loss)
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
            no = stop or _unlike(given, one) or _unmet(one, own, line, price, room)
            no = no and (f"{name}: not sent, {no[0]}", no[1])
            no = no or refusal(root, name, line, book.positions(root), archive[line], by_symbol)
            no = no or sold_refusal(root, name, symbol, told[0], ("zoo", "inc", "desk"))
            args = root, broker, told, own, line, price, sent, archive[line], one
            answer = book.Sent(name, 0, *no) if no else _buy(*args)
            book.chain(root, made, answer)
            sent.append(_answer(root, told[0], answer))


def _unlike(given: Handed, one: Ticket) -> tuple[str, Blocker] | None:
    """Why a strategy's ticket no longer stands: the board has answered it again since."""
    if given.newest.get(one.strategy) == one.answer:
        return None
    return "its newest answer is not the one its ticket was made on", Blocker.GATE


def _unmet(
    one: Ticket,
    asked: Decision,
    line: Line,
    price: tuple[Decimal, Decimal, Decimal | None],
    room: Settings,
) -> tuple[str, Blocker] | None:
    """Why a ticket's own terms cannot be met now: its fill, or a part under one share."""
    if one.own is None:
        return None
    if (part := one.own.parts.get(line.symbol)) is None:
        return "its ticket names no size for it, its prices were late", Blocker.GATE
    if late := BUYS_AT[one.own.fill]:
        return late, Blocker.GATE
    try:
        size(asked, line, *price[:2], Settings(room.capital * part, holdings=1), {}, price[2])
    except Refused as under:
        return f"its own size, {part} of the capital, is refused: {under}", Blocker.GATE
    return None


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
    an order, with what its strategy was judged in (SENT_ON)."""
    plain = replace(own, strategy=own.strategy.removeprefix(book.INC))  #: buy puts INC before it
    try:
        order = replace(incubation.buy(root, plain, line, *price), quantity=TICKET_SHARES)
    except Refused as refused:
        return book.Sent(order_id_of(own), 0, str(refused), Blocker.GATE)
    kept = root / SENT_ON
    rows = kept.read_text(encoding="utf-8") if kept.exists() else ""  # bounded: a row an order
    if f"\n{order.order_id}," not in rows:
        add(kept, SENT_HEADER, [(order.order_id, one.strategy, one.tier, one.judged)])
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
    """Each line a judged strategy holds and no longer wants (_wants) is sold, its own shares
    alone; one bought today waits for the next session, its buy's id being today's."""
    for symbol, (holder, opened) in sorted(_holders(root, book.Side.INC).items()):
        name = holder.removeprefix(FRONT)
        if name == holder or symbol not in due or opened >= told[0]:
            continue
        if _wants(given, name, symbol, told[0]):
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
