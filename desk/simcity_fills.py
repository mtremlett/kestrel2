"""simcity_fills - THE TRADE-FAITHFULNESS REPLAY (R-RUNNER-409). Each real paper buy is decided
again from the bars saved before its day, by the desk's own code (strategy.today, orders.size,
orders.gate), and must come out the same: the signal, the size, the stop, and no refusal, the
correlation cap among them (MSTR and IB1T move together). A difference names the fill and the
field. A zoo rule's intraday buy is decided again by `intraday.today` from its line's own bars of
its span, the session's up to the bar its id names, read from the one store (money-replay-intraday-
fills). `python -m desk.simcity_fills` replays the desk's own ledger; the code is 1 on one."""

from __future__ import annotations

import os
import re
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, localcontext
from functools import partial
from pathlib import Path

from desk import book, command, intraday, keeper, orders, restop, strategy, tickets
from desk.broker import Fill
from desk.intraday import Span
from desk.lines import TRADED, Line
from desk.orders import Refused, Schedule, Settings
from desk.rollup import Candle
from desk.store import Bar
from desk.strategy import Action

#: A line's session of one span on one day, from the one store (intraday.session at its path).
Sessions = Callable[[Line, Span, date], Sequence[Candle]]
#: An intraday order's id: its day, then the start of the bar it was decided on (a resend `-r<n>`).
_MOMENT = re.compile(r"(\d{8})-.+-(\d{4})[BS](?:-r\d+)?")
_RESENT = re.compile(r"-r\d+$")  #: the resend suffix of an order id
#: The paper capital from each day on: 10,000 until his 4 Dec ruling (O233) landed on the 5th.
CAPITALS = {date.min: Decimal(10_000), date(2026, 12, 5): command.CAPITAL}
#: The broker's fees from each day on: until the Tiered plan landed on the 5th the FIXED one, a
#: London line at least 3 of its own currency and no venue fees (measured on 47 fills, 3 Dec).
_FREE = Decimal(0)
_LEAST = replace(orders.FEES["LSE", "GBP"], minimum=Decimal(3), market=_FREE)
_FIXED = replace(_LEAST, market_least=_FREE, clearing=_FREE)
_LONDON = {("LSE", "GBP"): _FIXED, ("LSE", "USD"): _FIXED}
SCHEDULES = {date.min: {**orders.FEES, **_LONDON}, date(2026, 12, 5): orders.FEES}


@dataclass(frozen=True)
class Rules:
    """Each newer stop rule's first day: a stop set before it is held to the rule of its own."""

    zoo_atr: date = date.min  #: a zoo buy rests 2 ATR under, the floor before it (money-zoo-stops)
    lock: date = date.min  #: a raised desk stop may be the gain's lock (STP-03)


UNDATED = Rules()  #: today's rules on every day
#: The days the desk's own ledger met each rule.
STOP_RULES = Rules(zoo_atr=date(2026, 12, 5), lock=date(2026, 12, 13))


@dataclass(frozen=True)
class Mismatch:
    """One field of one fill the replay decides otherwise."""

    fill: str  #: the fill's execution id
    field: str  #: rule, signal, size, stop, refusal or correlation
    recorded: str
    replayed: str

    def words(self) -> str:
        """The mismatch as one line."""
        return f"fill {self.fill}: {self.field} recorded {self.recorded}, replayed {self.replayed}"


def _differs(f: Fill, field: str, recorded: object, replayed: object) -> list[Mismatch]:
    """The one field of the fill the replay decides otherwise, as the list it is told in."""
    return [Mismatch(f.execution_id, field, str(recorded), str(replayed))]


def replay(
    sessions: Sessions,
    archive: Mapping[Line, Sequence[Bar]],
    fills: Sequence[Fill],
    stops: Mapping[str, Decimal],
    room: Settings,
    rates: Mapping[str, Decimal],
    *,
    read: Mapping[str, Decimal] | None = None,
    unjudged: list[str] | None = None,
    capitals: Mapping[date, Decimal] | None = None,
    kept: Mapping[tuple[date, str], Decimal] | None = None,
    fees: Mapping[date, Schedule] | None = None,
    rules: Rules = UNDATED,
    counted: Mapping[str, Decimal] | None = None,
) -> tuple[Mismatch, ...]:
    """Every rule buy in fills (stops are its levels, "<buy>-stop"), decided again from the bars
    before its day with the book before it; a zoo intraday buy from `sessions`; a buy-back must
    leave its line flat. `read`: each zoo order's decision bar close as kept; a buy with none
    kept goes to `unjudged`. Sized with its day's capital, fees, pound; a desk buy at `counted`."""
    if counted is not None and unjudged is None:
        raise ValueError("`counted` needs `unjudged` to name the buys it leaves unsized")
    found, fills = _tickets(fills, archive, stops, rules)  #: the judged strategies', apart
    held, holders, zoo = dict[str, int](), dict[str, str](), dict[str, int]()  #: zoo: its shares
    for f in fills:
        name = orders.strategy_of(f.order_id)
        sized, fx = _of_day(f.day, room, rates, capitals, kept, fees)
        if f.quantity > 0 and name in intraday.ZOO_DAILY:
            before = {x: [b for b in bars if b.day < f.day] for x, bars in archive.items()}
            found += _zoo_daily(f, name, before, stops, zoo, sized, fx, read or {}, rules)
            holders.setdefault(f.symbol, name)
        elif f.quantity > 0 and name in intraday.ZOO_RULES:
            mine = {s: h for s, h in holders.items() if s in held}
            if _kept(f, read, unjudged):
                found += _intraday(f, name, sessions, stops, mine, read or {}, rules)
            holders.setdefault(f.symbol, name)
        elif (
            f.quantity > 0
            and name == orders.BUYBACK
            and (owed := -held.get(f.symbol, 0)) != f.quantity
        ):
            found.append(Mismatch(f.execution_id, "size", str(f.quantity), str(owed)))
        elif f.quantity > 0 and name not in ("stranger", orders.BUYBACK):
            found += _desk_buy(
                f, name, archive, stops, held, zoo, holders, sized, fx, counted, unjudged, rules
            )
            holders.setdefault(f.symbol, name)
        zoo = _with(zoo, f) if orders.is_zoo(f.order_id) else zoo
        held = _with(held, f)
    return tuple(found)


def _tickets(
    fills: Sequence[Fill],
    archive: Mapping[Line, Sequence[Bar]],
    stops: Mapping[str, Decimal],
    rules: Rules,
) -> tuple[list[Mismatch], list[Fill]]:
    """What the judged strategies' fills differ in (_ticket), and every fill not theirs; go flat's
    sale of their share is theirs, by its own name where the desk holds the line too (goflat)."""
    found, others = list[Mismatch](), list[Fill]()
    board, held = dict[str, int](), dict[str, int]()
    for f in fills:
        name = orders.strategy_of(f.order_id)
        alone = name == "goflat" and not held.get(f.symbol)
        flat = board.get(f.symbol, 0) and (alone or name == f"{book.INC}goflat")
        if name.startswith(tickets.FRONT) or flat:
            found, board = found + _ticket(f, archive, stops, rules), _with(board, f)
        else:
            others.append(f)
            held = _with(held, f)
    return found, others


def _ticket(
    f: Fill, archive: Mapping[Line, Sequence[Bar]], stops: Mapping[str, Decimal], rules: Rules
) -> list[Mismatch]:
    """A judged strategy's buy (desk.tickets): its decision is the board's, not the desk's, so what
    is proved again is the desk's part: a line it trades, one share, its stop 10% under its fill,
    or since raised to a level the stop rule reaches (_moved). A buy with no stop kept is named:
    every buy's is kept as it goes (book_parts2.rest)."""
    if f.quantity <= 0:
        return []
    line = next((x for x in TRADED if x.symbol == f.symbol), None)
    if line is None:
        return _differs(f, "rule", f.symbol, "no line the desk trades")
    if f.quantity != tickets.TICKET_SHARES:
        return _differs(f, "size", f.quantity, tickets.TICKET_SHARES)
    level, due = stops.get(f"{f.order_id}-stop"), orders.stop_under(line, f.price)
    if level is not None and f"{f.order_id}-trail" in stops:
        return _moved(f, archive, stops, rules)
    return [] if level == due else _differs(f, "stop", level or "none kept", due)


def _desk_buy(
    f: Fill,
    name: str,
    archive: Mapping[Line, Sequence[Bar]],
    stops: Mapping[str, Decimal],
    held: Mapping[str, int],
    zoo: Mapping[str, int],
    holders: Mapping[str, str],
    room: Settings,
    rates: Mapping[str, Decimal],
    counted: Mapping[str, Decimal] | None,
    unjudged: list[str] | None,
    rules: Rules,
) -> list[Mismatch]:
    """One desk buy decided again at its counted live price; with none kept it is not judged."""
    live = None if counted is None else counted.get(f.order_id)
    if unjudged is not None and counted is not None and live is None:
        unjudged.append(f.execution_id)  #: its size alone is not judged; rule, signal, stop are
    before = {x: [b for b in bars if b.day < f.day] for x, bars in archive.items()}
    own = {x: n - zoo.get(x, 0) for x, n in held.items() if n - zoo.get(x, 0)}
    return _one(
        f, name, before, stops, own, holders, room, rates, live, counted is None or live is not None
    ) + _moved(f, archive, stops, rules)


def _with(held: Mapping[str, int], f: Fill) -> dict[str, int]:
    """The shares by line after the fill, a line left flat dropped."""
    after = {**held, f.symbol: held.get(f.symbol, 0) + f.quantity}
    return {symbol: n for symbol, n in after.items() if n}


def _of_day(
    day: date,
    room: Settings,
    rates: Mapping[str, Decimal],
    capitals: Mapping[date, Decimal] | None,
    kept: Mapping[tuple[date, str], Decimal] | None,
    fees: Mapping[date, Schedule] | None,
) -> tuple[Settings, Mapping[str, Decimal]]:
    """The room and pounds a buy of `day` was sized with; a day with no rate kept raises."""
    if capitals is not None:
        room = replace(room, capital=capitals[max(d for d in capitals if d <= day)])
    if fees is not None:
        room = replace(room, fees=fees[max(d for d in fees if d <= day)])
    if kept is not None:
        rates = {currency: rate for (on, currency), rate in kept.items() if on == day}
    return room, rates


def _one(
    f: Fill,
    name: str,
    before: Mapping[Line, Sequence[Bar]],
    stops: Mapping[str, Decimal],
    held: Mapping[str, int],
    holders: Mapping[str, str],
    room: Settings,
    rates: Mapping[str, Decimal],
    live: Decimal | None = None,
    sized: bool = True,
) -> list[Mismatch]:
    """One buy decided again, the first field that differs told; sized at `live` if kept, and
    not sized at all when `sized` is False (no price kept)."""
    differs = partial(_differs, f)
    line = next(x for x in before if x.symbol == f.symbol)
    now = {x.symbol: bars for x, bars in before.items() if x.symbol == f.symbol}
    decided = strategy.today(now, {s: h for s, h in holders.items() if s in held and s in now})
    decision = next((d for d in decided if d.strategy == name), None)
    if decision is None:
        return differs("rule", name, "no decision from today()")
    if decision.action is not Action.BUY:
        return differs("signal", Action.BUY.name, decision.action.name)
    price = before[line][-1].close if live is None else live
    fx = rates[line.currency]
    try:
        order = orders.size(decision, line, price, fx, room, held)
        if not sized:  #: no price kept: the gate still judges the buy at the size it was made
            order = replace(order, quantity=f.quantity)
        orders.gate(order, room, held, moves=orders.moves(set(held), before, f.symbol))
    except Refused as refused:
        return differs(
            "correlation" if "above the cap" in str(refused) else "refusal", "bought", refused
        )
    if sized and order.quantity != f.quantity:
        return differs("size", f.quantity, order.quantity)
    level, due = _first(f, stops), orders.stop_under(line, f.price)
    if level is not None and level != due:
        return differs("stop", level, due)
    return []


def _zoo_daily(
    f: Fill,
    name: str,
    before: Mapping[Line, Sequence[Bar]],
    stops: Mapping[str, Decimal],
    zoo: Mapping[str, int],
    room: Settings,
    rates: Mapping[str, Decimal],
    read: Mapping[str, Decimal],
    rules: Rules,
) -> list[Mismatch]:
    """One zoo daily buy decided again as day_zoo._zoo_buy did: the rule's own run over its line,
    one share on the zoo's own allowance (ZOO_DAY) at `room`'s fees, counted against the zoo's
    own holdings and never the desk's five."""
    differs = partial(_differs, f)
    line = next(x for x in before if x.symbol == f.symbol)
    kept, last = read.get(_RESENT.sub("", f.order_id)), before[line][-1]
    if kept is not None and kept != last.close:  #: the bar before the buy was rewritten since
        return differs("bar", f"{kept} read", f"{last.close} now stored for {last.day}")
    with localcontext(strategy.ARITHMETIC):
        *_, d = strategy._run(name, intraday.ZOO_DAILY[name](), f.symbol, before[line], False, None)
    if d.action is not Action.BUY:
        return differs("signal", Action.BUY.name, d.action.name)
    price, fx = before[line][-1].close, rates[line.currency]
    level = orders.zoo_level(line, price, before[line])
    own = replace(orders.ZOO_DAY, fees=room.fees)
    try:
        order = replace(orders.size(d, line, price, fx, own, zoo, level=level), quantity=1)
        orders.gate(order, own, zoo)
    except Refused as refused:
        return differs("refusal", "bought", refused)
    if f.quantity != 1:
        return differs("size", f.quantity, 1)
    first, due = _first(f, stops), _zoo_due(f, line, level, rules)
    return differs("stop", first, due) if first is not None and first != due else []


def _kept(f: Fill, read: Mapping[str, Decimal] | None, unjudged: list[str] | None) -> bool:
    """False, the buy's id told to `unjudged`, when `read` has bars but none kept for this order."""
    if not read or _RESENT.sub("", f.order_id) in read:
        return True
    if unjudged is not None:
        unjudged.append(f.execution_id)
    return False


def _intraday(
    f: Fill,
    name: str,
    sessions: Sessions,
    stops: Mapping[str, Decimal],
    held: Mapping[str, str],
    read: Mapping[str, Decimal],
    rules: Rules,
) -> list[Mismatch]:
    """One zoo buy decided again as bar_rounds decided it: the rule worked up its line's session
    to the bar its id names, the position read from `held`; one share, its stop the zoo's level
    of those bars. A buy whose bar, line or session is not to be found is named, never skipped."""
    differs = partial(_differs, f)
    make, moment = intraday.ZOO_RULES[name], _MOMENT.fullmatch(f.order_id)
    line = next((x for x in TRADED if x.symbol == f.symbol), None)
    if moment is None or line is None:
        return differs("rule", name, f"no bar's moment or line of the master in {f.order_id}")
    at = datetime.strptime("".join(moment.groups()), "%Y%m%d%H%M").replace(tzinfo=UTC)
    try:
        seen = [c for c in sessions(line, make().span, at.date()) if c.start <= at]
    except LookupError as missing:  #: the store never held the span for the line: named
        return differs("rule", name, f"no {make().span.name} bars of {line.symbol}: {missing}")
    if [c.start for c in seen[-1:]] != [at]:
        return differs("rule", name, f"no {make().span.name} bar of {line.symbol} at {at}")
    kept = read.get(_RESENT.sub("", f.order_id))
    if kept is not None and kept != seen[-1].close:  #: the store's bar is not the one the desk read
        return differs("bar", f"{kept} read", f"{seen[-1].close} now stored for {at}")
    (decision,) = intraday.today(line.venue, {line.symbol: seen}, held, {name: make})
    if decision.action is not Action.BUY:
        return differs("signal", Action.BUY.name, decision.action.name)
    if f.quantity != 1:  #: the zoo buys one share (bar_rounds._rule_round)
        return differs("size", f.quantity, 1)
    wide = orders.zoo_level(line, seen[-1].close, seen)
    level, due = _first(f, stops), _zoo_due(f, line, wide, rules)
    return differs("stop", level, due) if level is not None and level != due else []


def _zoo_due(f: Fill, line: Line, wide: Decimal, rules: Rules) -> Decimal:
    """The stop a zoo buy of its day rests at: `wide` (2 ATR), the floor under its fill before."""
    return wide if f.day >= rules.zoo_atr else orders.stop_under(line, f.price)


def _moved(
    f: Fill, archive: Mapping[Line, Sequence[Bar]], stops: Mapping[str, Decimal], rules: Rules
) -> list[Mismatch]:
    """A desk buy's stop raised since (`<id>-trail`) is the level the stop rule reaches on some
    session after the buy, decided again from the bars to that session: the chandelier or the gain's
    lock (from `rules.lock` on, the day the stop moves being the next session's) over the level
    under the fill. A raised level no session reaches is named, a moved stop."""
    kept = stops.get(f"{f.order_id}-stop")
    if kept is None or f"{f.order_id}-trail" not in stops:
        return []
    line = next((x for x in archive if x.symbol == f.symbol), None)
    if line is None:
        return _differs(f, "stop move", kept, "no bars of its line")
    floor, bars = orders.stop_under(line, f.price), archive[line]
    days = [b.day for b in bars[1:]] + [b.day + timedelta(days=1) for b in bars[-1:]]
    reached = {
        max(
            x for x in (floor, restop.chandelier(line, seen, f.day), _lock(f, seen, on, rules)) if x
        )
        for i, on in zip(range(len(bars)), days, strict=True)
        if bars[i].day > f.day and (seen := bars[: i + 1])
    }
    return [] if kept in reached else _differs(f, "stop move", kept, max(reached, default=floor))


def _lock(f: Fill, seen: Sequence[Bar], on: date, rules: Rules) -> Decimal | None:
    """The gain's lock on the session's close (restop.locked), the buy price being the fill's; none
    for a move made on `on`, before the lock's first day."""
    return restop.locked(f.price, seen[-1].close) if on >= rules.lock else None


def _first(f: Fill, stops: Mapping[str, Decimal]) -> Decimal | str | None:
    """The stop a buy was bought with: its kept level, or, raised since (restop marks it
    `<id>-trail`), the fill less its R (`<id>-risk`); a raised one with no R kept is named."""
    if f"{f.order_id}-trail" not in stops:
        return stops.get(f"{f.order_id}-stop")
    risk = stops.get(f"{f.order_id}-risk")
    return "raised, its first stop not kept" if risk is None else f.price - risk


def main(env: Mapping[str, str] = os.environ) -> int:
    """THE COMMAND: the desk's ledger replayed from the saved store; 1 if any fill differs."""
    now, data = datetime.now(UTC), Path(env["KESTREL2_DATA"])
    root = data / command.ROOT
    saved, _parked = keeper.saved(data, now.date(), TRADED)
    unjudged: list[str] = []
    found = replay(
        partial(intraday.session, data / keeper.HOT),
        saved,
        book.fills(root),
        book.levels(root),
        Settings(command.CAPITAL),
        command.rates(data, now.date()),
        read={c.order_id: c.bar_close for c in book.chains(root)},
        unjudged=unjudged,
        capitals=CAPITALS,
        kept=book.rates_kept(root),
        fees=SCHEDULES,
        rules=STOP_RULES,
    )
    lines = [m.words() for m in found] + [
        f"fill {i}: not judged, no decision bar kept" for i in unjudged
    ]
    print(*lines or ("every fill replays the same",), sep="\n")  # noqa: T201 - the answer
    return int(bool(found))


if __name__ == "__main__":
    sys.exit(main())
