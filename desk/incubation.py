"""EASING 3, THE DESK'S HALF (R-RUNNER-232): a rule the ladder calls INCUBATE trades on paper only,
at one fixed small size and on its own book line (its strategy name begins INC), apart from the
desk's rules. It is promoted only on its live paper record and his yes, never by the ladder. The
day trades the rules it is handed (trade); the send path's gate and stops are the desk's own."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal, localcontext
from functools import cache, partial
from importlib import import_module
from pathlib import Path

import desk
from desk import book, day_parts, goflat, strategy, trend, venues
from desk.book import INC as INC  # noqa: PLC0414 - the one home is book.INC; given from here
from desk.broker import Broker
from desk.day_parts import _barred
from desk.day_send import _answer, _holders, _send, refusal, sold_refusal
from desk.halt import Blocker
from desk.lines import TRADED, Line
from desk.orders import Order, Refused, Sale, Settings, order_id_of, size, traded_value
from desk.risk import Exposure, Restart, Standing
from desk.store import Bar
from desk.strategy import Action, Decision, Rule

POSITION = Decimal(250)  #: pounds a position may cost, fixed whatever the rule
MOST_OPEN = 10  #: the most positions open at once
SMALL = Settings(POSITION, holdings=1)  #: one position is the whole of the pounds
#: the paper switch, a file in the desk's root: a line a rule, its name then its symbols
INCUBATE_ON = "INCUBATE"


@dataclass(frozen=True)
class Incubated:
    """A rule the ladder calls INCUBATE, as the day is handed it; none handed is the switch off."""

    name: str  #: as the ladder's verdict names it; its book line is INC and this
    rule: type[Rule]
    symbols: frozenset[str]  #: the lines of its basket
    killed: bool = False  #: by the ladder's verdict: it buys nothing, and still sells


def rules() -> dict[str, type[Rule]]:
    """The rules a ladder's INCUBATE may name, as lab/promotion.py's RULES: the desk's five and
    every eponymous file's; never the zoo's machinery (Grimes's, the wiring rule), never judged."""
    files = sorted(Path(desk.__file__).parent.glob("eponymous_*.py"))
    found = (import_module(f"desk.{path.stem}").EPONYMOUS for path in files)
    return {**strategy.STRATEGIES, **{name: rule for one in found for name, rule in one.items()}}


def handed(root: Path) -> tuple[Incubated, ...]:
    """THE INCUBATION'S PAPER SWITCH (B6: off by default): each line of the INCUBATE_ON file, a
    rule's name then its symbols, resolved through the desk's rule tables (rules); a name they
    lack, one named twice or with no symbol, or a symbol no traded line has, is refused by name.
    No file: nothing is incubated."""
    path, known, made = root / INCUBATE_ON, rules(), dict[str, Incubated]()
    traded = {line.symbol for line in TRADED}
    if not path.exists():
        return ()
    text = path.read_text(encoding="utf-8")  # bounded: his hand-written list of a few rules
    for name, *symbols in (line.split() for line in text.splitlines() if line.strip()):
        if name not in known:
            raise ValueError(f"{path}: {name!r} is no rule of the desk's")
        if name in made or not symbols:
            raise ValueError(f"{path}: {name!r} is named twice or with no symbol")
        if stray := sorted(set(symbols) - traded):
            raise ValueError(
                f"{path}: {name!r} names {', '.join(map(repr, stray))}, on no traded line"
            )
        made[name] = Incubated(name, known[name], frozenset(symbols))
    return tuple(made.values())


def is_incubating(order_id: str) -> bool:
    """Whether the order, or the stop it left, is an incubating rule's."""
    return book.kind(order_id) == "inc"


def held(root: Path) -> dict[str, int]:
    """The lines held on the incubation line: its own shares of each (book.own), apart from the
    desk's or the zoo's shares of the same line (zoo-own-side)."""
    return book.own(root, book.positions(root), book.Side.INC)


def standing(root: Path, day: date) -> Standing:
    """WHERE THE INCUBATION STANDS, ON ITS OWN SIDE ALONE (never the desk's loss, never its record):
    the net pounds its round trips lost that closed in their venue's session before today (none
    if none did, as the desk's), and over today's ISO week, after every cost, so the gate's loss
    limits stop it as they stop the desk (pattern 27: an older loss is the week's, never the
    day's); its new lines are those it first bought today."""
    closed = [
        t
        for t in book.round_trips(root, TRADED)
        if is_incubating(t.buy.order_id) and t.sell.day < day
    ]
    venue, this = {line.symbol: line.venue for line in TRADED}, day.isocalendar()[:2]
    week = sum((t.profit for t in closed if t.sell.day.isocalendar()[:2] == this), Decimal(0))
    before = {
        v: venues.sessions(v, day - goflat.DAYS, day - timedelta(1))[-1] for v in venue.values()
    }
    last = sum((t.profit for t in closed if t.sell.day >= before[venue[t.sell.symbol]]), Decimal(0))
    new = {
        f.symbol
        for f in book.fills(root)
        if f.day == day and f.quantity > 0 and is_incubating(f.order_id)
    }
    return Standing(max(-last, Decimal(0)), max(-week, Decimal(0)), len(new))


def buy(
    root: Path, decision: Decision, line: Line, price: Decimal, fx: Decimal, market: Decimal | None
) -> Order:
    """An INCUBATE rule's buy, booked on the incubation line and sized to POSITION pounds; one past
    MOST_OPEN open is refused, as the gate refuses a line past the desk's."""
    mine = held(root)
    if line.symbol not in mine and len(mine) >= MOST_OPEN:
        raise Refused(f"{decision.strategy}-{line.symbol}: {len(mine)} open, at most {MOST_OPEN}")
    named = replace(decision, strategy=INC + decision.strategy)
    return size(named, line, price, fx, SMALL, mine, market)


def trade(
    root: Path,
    broker: Broker,
    told: tuple[date, book.Tell | None],
    due: Mapping[str, Line],
    archive: Mapping[Line, Sequence[Bar]],
    rates: Mapping[str, Decimal],
    sent: list[book.Sent],
    rules: Sequence[Incubated],
    room: Settings,
    market: Mapping[str, Sequence[Bar]] | None = None,
) -> None:
    """THE INCUBATION ROUND, PAPER ONLY, NEVER EVIDENCE OF AN EDGE (B6): after the desk's and the
    zoo's orders each rule handed decides on each of its lines due today, holding what it bought
    on the incubation line: a sale sells it, a buy is refused as the desk's are (_bought), a
    killed rule's always (_barred). Each answer is intended, chained and added to the round's
    (sent), under the round's one cap. room: the desk's pot, for a big fall (back)."""
    by_symbol = trend.by_symbol(archive, market)
    back = cache(partial(day_parts.restart, root, room, told[0], by_symbol))
    watch = partial(day_parts._watch, root, archive, rates)
    pot = replace(SMALL, market_capital=room.capital)
    buy = partial(_bought, root, broker, told)
    for mine in rules:
        for symbol in sorted(mine.symbols & due.keys()):
            line, held = due[symbol], book.positions(root)
            holder, opened = _holders(root, book.Side.INC).get(symbol, ("", None))
            last = holder == INC + mine.name
            with localcontext(strategy.ARITHMETIC):
                *_, d = strategy._run(mine.name, mine.rule(), symbol, archive[line], last, opened)
            if d.action is Action.HOLD:
                continue
            own = replace(d, strategy=INC + d.strategy)
            name = order_id_of(own)
            made = book.intend(root, name, (own.strategy, symbol, d.day), archive[line][-1])
            if d.action is Action.SELL:
                sale = Sale(name, line, book.side(root, held, name)[symbol], session=d.day)
                answer = _send(root, broker, sale, SMALL, told[1], None, round_=sent)
            elif mine.killed:
                answer = _barred(own)
            else:
                price = archive[line][-1].close, rates[line.currency]
                answer = buy(d, line, price, sent, archive[line], by_symbol, back, watch, pot)
            book.chain(root, made, answer)
            sent.append(_answer(root, told[0], answer))


def _bought(
    root: Path,
    broker: Broker,
    told: tuple[date, book.Tell | None],
    d: Decision,
    line: Line,
    price: tuple[Decimal, Decimal],
    round_: Sequence[book.Sent],
    bars: Sequence[Bar],
    by_symbol: Mapping[str, Sequence[Bar]],
    back: Callable[[], Restart | str | None],
    watch: Callable[[str], tuple[Exposure, dict[str, tuple[float, ...]]]],
    pot: Settings,
) -> book.Sent:
    """An incubating rule's buy at the line's last close: refused as the desk's own buy is (a line
    held, parked, sold this morning, or against the trend or market filters), sized by buy, and
    sent through the one gate at pot (SMALL, capped by the desk's share) under its own standing
    (none of the desk's loss, only its new lines), given watch's pounds and moves and its close's
    age. After a big fall it waits for his restart rule, as the desk's buys do."""
    (day, tell), name = told, order_id_of(replace(d, strategy=INC + d.strategy))
    no = refusal(root, name, line, book.positions(root), bars, by_symbol)
    if no := no or sold_refusal(root, name, d.symbol, day, ("zoo", "inc", "desk")):
        return book.Sent(name, 0, *no)
    try:
        order = buy(root, d, line, *price, None)
    except Refused as refused:
        return book.Sent(name, 0, str(refused), Blocker.GATE)
    if isinstance(again := back(), str):
        return book.Sent(name, 0, f"{name}: no buy after a big fall, {again}", Blocker.GATE)
    stands = replace(standing(root, day), restart=again)
    pounds, moves = watch(d.symbol)
    order = replace(order, aged=day_parts.closed_age(line, bars[-1].day, day))
    limits = stands, pounds, moves, round_, traded_value(bars, price[1])
    return _send(root, broker, order, pot, tell, *limits)
