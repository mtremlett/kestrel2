"""simcity_fills - THE TRADE-FAITHFULNESS REPLAY (R-RUNNER-409). Each real paper buy is decided
again from the bars saved before its day, by the desk's own code (strategy.today, orders.size,
orders.gate), and must come out the same: the signal, the size, the stop, and no refusal, the
correlation cap among them (MSTR and IB1T move together). A difference names the fill and the
field. A zoo rule's intraday buy is decided again by `intraday.today` from its line's own bars of
its span, the session's up to the bar its id names, read from the one store (money-replay-intraday-
fills). The four-line holding's buy is decided again by its own rule (_held_rule). A judged
strategy's buy is held to the ticket, the board's answers and the best-five places kept (_Board).
`python -m desk.simcity_fills` replays the desk's own ledger; the code is 1 on one."""

from __future__ import annotations

import csv
import json
import os
import re
import sys
import tempfile
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, localcontext
from enum import Enum
from functools import partial
from pathlib import Path
from typing import Any

from desk import (
    balanced,
    book,
    book_parts2,
    command,
    incubation,
    intraday,
    keeper,
    orders,
    restop,
    strategy,
    tickets,
    venues,
)
from desk.broker import Fill, Pretend
from desk.intraday import Span
from desk.lines import TRADED, Line
from desk.orders import Order, Refused, Schedule, Settings
from desk.rollup import Candle
from desk.store import Bar
from desk.strategy import Action, Decision

#: A line's session of one span on one day, from the one store (intraday.session at its path).
Sessions = Callable[[Line, Span, date], Sequence[Candle]]
#: An intraday order's id: its day, then the start of the bar it was decided on (a resend `-r<n>`).
_MOMENT = re.compile(r"(\d{8})-.+-(\d{4})[BS](?:-r\d+)?")
_RESENT = re.compile(r"-r\d+$")  #: the resend suffix of an order id
PLACES_KEPT = Path("judge", "top_five.jsonl")  #: each run of the best five, beside the desk's root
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
    tiered: date = date.min  #: the Tiered fee's first day: a London buy before paid the fixed one
    grid: date = date.min  #: a trail is floored onto the price grid from here; before, unrounded


UNDATED = Rules()  #: today's rules on every day
#: The days the desk's own ledger met each rule.
STOP_RULES = Rules(zoo_atr=date(2026, 12, 5), lock=date(2026, 12, 13), grid=date(2026, 12, 8))


@dataclass(frozen=True)
class Mismatch:
    """One field of one fill the replay decides otherwise."""

    fill: str  #: the fill's execution id
    field: str  #: rule, signal, size, stop, refusal, correlation, shares or lines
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
    data: Path | None = None,
) -> tuple[Mismatch, ...]:
    """Every rule buy in fills (stops are its levels, "<buy>-stop"), decided again from the bars
    before its day with the book before it; a zoo intraday buy from `sessions`; a buy-back must
    leave its line flat. `read`: each zoo order's decision bar close as kept; a buy with none
    kept goes to `unjudged`. Sized with its day's capital, fees, pound; a desk buy at `counted`.
    A judged strategy's buy is held to the board's part as kept in `data`, when it is given."""
    if counted is not None and unjudged is None:
        raise ValueError("`counted` needs `unjudged` to name the buys it leaves unsized")
    found, counts = list[Mismatch](), _Counts()
    board = None if data is None else _Board(data)
    for f in fills:
        name, wrong = orders.strategy_of(f.order_id), list[Mismatch]()
        sized, fx = _of_day(_decided(f)[0], room, rates, capitals, kept, fees, rules)
        if not _ruled(f):
            pass  #: no decision to make again: its shares alone are proved, by the count
        elif name in intraday.ZOO_DAILY:
            before = {x: [b for b in bars if b.day < f.day] for x, bars in archive.items()}
            zoo = counts.of(_Owner.ZOO)
            wrong = _zoo_daily(f, name, before, stops, zoo, sized, fx, read or {}, rules)
        elif name in intraday.ZOO_RULES:
            if _kept(f, read, unjudged):
                mine = counts.rules(_Owner.ZOO)
                wrong = _intraday(f, name, sessions, stops, mine, read or {}, rules)
        elif name.startswith(tickets.FRONT):
            wrong = _ticket(f, archive, stops, rules) or (board.unbacked(f) if board else [])
        else:
            wrong = _desk_buy(
                f, name, fills, archive, stops, counts, sized, fx, counted, unjudged, rules
            )
        miscounted = counts.add(f)
        found += wrong or miscounted  #: a fill's first difference is told, never two for one cause
    return (*found, *(m for left in counts.short.values() for m in left))


def _ruled(f: Fill) -> bool:
    """A buy some rule decided: no sale, no stranger's shares, no buy-back."""
    return f.quantity > 0 and orders.strategy_of(f.order_id) not in ("stranger", orders.BUYBACK)


def _decided(f: Fill) -> tuple[date, date]:
    """The day a buy was decided and sized for, and the session before it: the holding's by its
    order's id (a buy left working may fill later), any other's the day of its fill."""
    if orders.strategy_of(f.order_id) != orders.BALANCED_WORD:
        return f.day, f.day
    eve = datetime.strptime(f.order_id[:8], "%Y%m%d").replace(tzinfo=UTC).date()
    ahead = venues.sessions(balanced.BALANCED_LINES[0].venue, eve, eve + timedelta(days=14))
    return next(d for d in ahead if d > eve), eve


class _Owner(Enum):
    """Whose a share is: the book's three sides (book.Side), the incubation's parted in two."""

    DESK = "the desk"
    ZOO = "the zoo"
    INCUBATION = "an INCUBATE rule"
    BOARD = "a judged strategy"


class _Counts:
    """THE ONE RUNNING COUNT: each owner's own shares of each line and the buy that opened them,
    checked after every fill. None sells more than it holds (named, unless a buy-back then repaid
    it), and a buy-back leaves its line flat. None but the desk, whose size the gate decides again,
    adds to a line it holds; the zoo and a judged strategy hold one share of a line, and the
    incubation's side of the book MOST_OPEN lines."""

    def __init__(self) -> None:
        self._shares = Counter[tuple[_Owner, str]]()
        self._opened = dict[tuple[_Owner, str], Fill]()
        self.short = dict[str, list[Mismatch]]()  #: by line, over-sold and not yet repaid

    def of(self, *owners: _Owner) -> dict[str, int]:
        """The shares of each line these owners hold together; a line they hold none of is out."""
        lines = Counter[str]()
        for (owner, symbol), n in self._shares.items():
            lines[symbol] += n if owner in owners else 0
        return {symbol: n for symbol, n in lines.items() if n}

    def rules(self, owner: _Owner) -> dict[str, str]:
        """The rule holding each line of the owner's; a stranger's shares have none."""
        held = {s: self._opened[owner, s] for s, n in self.of(owner).items() if n > 0}
        named = {s: orders.strategy_of(f.order_id) for s, f in held.items()}
        return {s: name for s, name in named.items() if name != "stranger"}

    def owner(self, f: Fill) -> _Owner:
        """Whose the fill is: by its order's id; go flat's sale by who holds the line (goflat: one
        name when one side holds it, each side's own when more do), a buy-back's by who is short."""
        name = orders.strategy_of(f.order_id)
        on = {o: self._shares[o, f.symbol] for o in _Owner}
        holding = [o for o in on if on[o] > 0]
        if name == orders.BUYBACK:
            return min(on, key=lambda o: on[o])
        if name == "goflat" and len(holding) == 1:
            return holding[0]
        side = book.side_of(f.order_id)
        if side is not book.Side.INC:
            return _Owner.ZOO if side is book.Side.ZOO else _Owner.DESK
        flat = name == f"{book.INC}goflat" and on[_Owner.INCUBATION] <= 0
        return _Owner.BOARD if flat or name.startswith(tickets.FRONT) else _Owner.INCUBATION

    def add(self, f: Fill) -> list[Mismatch]:
        """The fill counted on its owner's shares, and what is wrong with the count after it."""
        owner, owed = self.owner(f), -self.of(*_Owner).get(f.symbol, 0)
        left = self._shares[owner, f.symbol] = (was := self._shares[owner, f.symbol]) + f.quantity
        told = f"{f.quantity}, {owner.value} left {left}"
        buyback = orders.strategy_of(f.order_id) == orders.BUYBACK
        if (
            buyback
            and left > 0
            or f.quantity > 0 >= was
            or f.quantity > 0
            and owner is _Owner.DESK
            and self._unnamed(owner, f.symbol)
        ):
            self._opened[owner, f.symbol] = f
        if buyback:
            self.short.pop(f.symbol, None)
            return [] if f.quantity == owed else _differs(f, "size", f.quantity, owed)
        if f.quantity < 0:
            if left < 0:
                self.short.setdefault(f.symbol, []).extend(_differs(f, "shares", told, -was))
            return []
        return [] if owner is _Owner.DESK else self._over(f, owner, left, told)

    def _unnamed(self, owner: _Owner, symbol: str) -> bool:
        """The line's opening fill was a stranger's or a buy-back's: no rule's."""
        return orders.strategy_of(self._opened[owner, symbol].order_id) in (
            "stranger",
            orders.BUYBACK,
        )

    def _over(self, f: Fill, owner: _Owner, left: int, told: str) -> list[Mismatch]:
        """A buy past the limit of an owner that is not the desk."""
        inc = _Owner.INCUBATION, _Owner.BOARD
        if self._opened[owner, f.symbol].order_id != f.order_id:
            return _differs(f, "shares", told, "none: the line was held")
        if owner is not _Owner.INCUBATION and left > 1:
            return _differs(f, "shares", told, 1)
        if owner in inc and (lines := len(self.of(*inc))) > incubation.MOST_OPEN:
            return _differs(f, "lines", lines, f"at most {incubation.MOST_OPEN}")
        return []


def _ticket(
    f: Fill, archive: Mapping[Line, Sequence[Bar]], stops: Mapping[str, Decimal], rules: Rules
) -> list[Mismatch]:
    """A judged strategy's buy (desk.tickets): its decision is the board's, not the desk's, so what
    is proved again is the desk's part: a line it trades, one share, its stop 10% under its fill,
    or since raised to a level the stop rule reaches (_moved). A buy with no stop kept is named:
    every buy's is kept as it goes (book_parts2.rest)."""
    line = next((x for x in TRADED if x.symbol == f.symbol), None)
    if line is None:
        return _differs(f, "rule", f.symbol, "no line the desk trades")
    if f.quantity != tickets.TICKET_SHARES:
        return _differs(f, "size", f.quantity, tickets.TICKET_SHARES)
    level, due = stops.get(f"{f.order_id}-stop"), orders.stop_under(line, f.price)
    if level is not None and f"{f.order_id}-trail" in stops:
        return _moved(f, archive, stops, rules)
    return [] if level == due else _differs(f, "stop", "none kept" if level is None else level, due)


class _Board:
    """The board's part of a judged strategy's buy, from what is kept: the ticket the desk sent, the
    board's answers up to the fill and the runs of the best five. Read once, and never written."""

    def __init__(self, data: Path) -> None:
        self._tiers = dict[str, str]()  #: each order sent on a ticket, and the tier written there
        self._answers = dict[str, list[tuple[date, str]]]()  #: by name as an order's id carries it
        if (sent := data / command.ROOT / tickets.SENT_ON).exists():
            with sent.open(newline="", encoding="utf-8") as kept:
                self._tiers = {row["order"]: row["tier"] for row in csv.DictReader(kept)}
        if (board := data / tickets.BOARD_KEPT).exists():
            with board.open(encoding="utf-8") as rows:
                for row in map(json.loads, rows):
                    answer = date.fromisoformat(row["judged"]), str(row["verdict"])
                    self._answers.setdefault(tickets.said(row["strategy"]), []).append(answer)
        self._runs = list[dict[str, Any]]()  #: each run of the best five, as the ranking kept it
        if (places := data / PLACES_KEPT).exists():
            with places.open(encoding="utf-8") as rows:
                self._runs = [json.loads(row) for row in rows]

    def unbacked(self, f: Fill) -> list[Mismatch]:
        """The buy named when no ticket is kept for its order, or no answer that counts allows the
        ticket's tier: the last judged by the day in the order's id, and each after it up to the
        fill's day, so one changed later that day blames no right buy. A top five ticket's is held
        to its place instead (_unplaced)."""
        name = orders.strategy_of(f.order_id).removeprefix(tickets.FRONT)
        tier = self._tiers.get(_RESENT.sub("", f.order_id))
        if tier is None:
            return _differs(f, "rule", name, "no ticket kept for its order")
        passed, trial, top = tickets.TIERS
        allowing = {passed: {passed}, trial: {trial, passed}}  #: a pass, its last year unseen
        if tickets.is_wiring(f.order_id):  #: its strategy's answer allows it, and no other tier
            allowing, name = {tickets.WIRING_TEST: {trial, passed}}, name[len(tickets.WIRING) :]
        if tier not in (*allowing, top):
            return _differs(f, "rule", f"{name} on {tier}", "no tier the desk knows")
        eve = datetime.strptime(f.order_id[:8], "%Y%m%d").replace(tzinfo=UTC).date()
        kept = self._answers.get(name, [])
        counting = [v for on, v in kept if on <= eve][-1:]
        counting += [v for on, v in kept if eve < on <= f.day]
        if not counting:
            return _differs(f, "rule", f"{name} on {tier}", f"no answer of the board by {f.day}")
        if tier == top:  #: a place is no verdict: the ranking gives it, by its own rule
            why = self._unplaced(name, eve, f.day)
            return _differs(f, "rule", f"{name} on {tier}", why) if why else []
        if allowing[tier] & set(counting):
            return []
        return _differs(f, "rule", f"{name} on {tier}", f"the board said {', '.join(counting)}")

    def _unplaced(self, name: str, eve: date, day: date) -> str:
        """Why no run of the best five read at the close `eve`, and made by `day`, gave the name a
        place in the weather at that close, in the last such run's own words; "" when one did."""
        runs = [
            run
            for run in self._runs
            if run["day"] == eve.isoformat() and datetime.fromisoformat(run["at"]).date() <= day
        ]
        if not runs:
            return f"no ranking of the close of {eve} kept by {day}"
        if any(name in map(tickets.said, run["in"].get(run["weather"], [])) for run in runs):
            return ""
        last = runs[-1]
        barred = {tickets.said(who): str(why) for who, why in last["out"].items()}
        if name in barred:
            return f"barred from a place: {barred[name]}"
        if name not in map(tickets.said, last["figures"]):
            return f"not in the ranking of the close of {eve}"
        return f"ranked, but given no place in {last['weather']} at the close of {eve}"


def _desk_buy(
    f: Fill,
    name: str,
    fills: Sequence[Fill],
    archive: Mapping[Line, Sequence[Bar]],
    stops: Mapping[str, Decimal],
    counts: _Counts,
    room: Settings,
    rates: Mapping[str, Decimal],
    counted: Mapping[str, Decimal] | None,
    unjudged: list[str] | None,
    rules: Rules,
) -> list[Mismatch]:
    """One desk buy decided again at its counted live price; with none kept it is not judged.
    The holding's (_holding) is sized at its last close, so no live price is asked for."""
    if name == orders.BALANCED_WORD:
        return _holding(f, fills, archive, stops, room, rates) or _moved(f, archive, stops, rules)
    live = None if counted is None else counted.get(f.order_id)
    if unjudged is not None and counted is not None and live is None:
        unjudged.append(f.execution_id)  #: its size alone is not judged; rule, signal, stop are
    before = {x: [b for b in bars if b.day < f.day] for x, bars in archive.items()}
    own, holders = counts.of(_Owner.DESK), counts.rules(_Owner.DESK)
    return _one(
        f, name, before, stops, own, holders, room, rates, live, counted is None or live is not None
    ) + _moved(f, archive, stops, rules)


def _holding(
    f: Fill,
    fills: Sequence[Fill],
    archive: Mapping[Line, Sequence[Bar]],
    stops: Mapping[str, Decimal],
    room: Settings,
    rates: Mapping[str, Decimal],
) -> list[Mismatch]:
    """One buy of the four-line holding decided again by its own rule (_held_rule). An order filled
    in parts is judged once, whole, at its last; a share either way is a fee's, and right."""
    line = next((x for x in balanced.BALANCED_LINES if x.symbol == f.symbol), None)
    if line is None:
        return _differs(f, "rule", f.symbol, "none: not one of the holding's lines")
    order = _RESENT.sub("", f.order_id)
    parts = [x for x in fills if x.quantity > 0 and _RESENT.sub("", x.order_id) == order]
    if f.execution_id == parts[-1].execution_id:
        made = _held_rule(line, _decided(f), fills[: fills.index(parts[0])], archive, room, rates)
        if isinstance(made, str):
            return _differs(f, "rule", orders.BALANCED_WORD, made)
        if abs((bought := sum(x.quantity for x in parts)) - made.quantity) > 1:
            return _differs(f, "size", bought, made.quantity)
    level, due = _first(f, stops), orders.stop_under(line, f.price)
    return [] if level is None or level == due else _differs(f, "stop", level, due)


def _held_rule(
    line: Line,
    days: tuple[date, date],
    earlier: Sequence[Fill],
    archive: Mapping[Line, Sequence[Bar]],
    room: Settings,
    rates: Mapping[str, Decimal],
) -> Order | str:
    """The order the holding's own code makes over the book as it stood, or why it makes none. The
    book is kept in a scratch folder, never the desk's. A line not held shares the cash free before
    that day's first buys (balanced._aims), sized at the last close as the desk does."""
    eve, symbol = days[1], line.symbol
    saved = {x: [b for b in bars if b.day <= eve] for x, bars in archive.items()}
    alike = f"{eve:%Y%m%d}-{orders.BALANCED_WORD}-"
    todays = [x for x in earlier if x.quantity > 0 and x.order_id.startswith(alike)]
    with tempfile.TemporaryDirectory() as scratch:
        root = Path(scratch)
        book_parts2._record(root, [x for x in earlier if x not in todays])
        had = book.own(root, book.positions(root), book.Side.DESK)
        book_parts2._record(root, [x for x in todays if x.symbol in had])  #: the top-ups made first
        held = book.own(root, book.positions(root), book.Side.DESK)
        aims = balanced._aims(root, saved, rates, days, room, {}, every=symbol in had)
        if not isinstance(aims, dict):
            return f"none: {aims[0][1]}"
        aim = aims[symbol]
        if symbol in had:
            aim = _topped(root, symbol, days, aims, held, saved, room, rates)
    if aim[0] < 1:
        return "none: the line was held, or no cash was left for it"
    decision, bars = Decision(orders.BALANCED_WORD, symbol, eve, Action.BUY), saved[line]
    fx, own = rates[line.currency], replace(room, shares=aim[0])
    traded = orders.traded_value(bars, fx)
    try:
        return orders.size(
            decision, line, bars[-1].close, fx, own, held, traded=traded, full_pounds=aim[1]
        )
    except Refused as refused:
        return f"none: {refused}"


def _topped(
    root: Path,
    symbol: str,
    days: tuple[date, date],
    aims: Mapping[str, tuple[int, Decimal]],
    held: Mapping[str, int],
    saved: Mapping[Line, Sequence[Bar]],
    room: Settings,
    rates: Mapping[str, Decimal],
) -> tuple[int, Decimal]:
    """A held line's aim at the month-end re-set (balanced._reset): past the band, on the month's
    first session alone, held to the cash left; no shares when the re-set buys none."""
    day, eve = days
    price = {
        x.symbol: balanced._close(saved[x], day) * rates[x.currency]
        for x in balanced.BALANCED_LINES
    }
    band = room.capital * balanced.RESET_BAND
    more = balanced.month_end_reset({symbol: aims[symbol][0]}, held, price, band)
    if eve.month == day.month or not more or more[0][1] < 0:
        return 0, Decimal(0)
    #: no buy works in the scratch folder, so its broker is never asked
    return balanced._affordable(root, Pretend({}, {}), day, symbol, aims, price)


def _of_day(
    day: date,
    room: Settings,
    rates: Mapping[str, Decimal],
    capitals: Mapping[date, Decimal] | None,
    kept: Mapping[tuple[date, str], Decimal] | None,
    fees: Mapping[date, Schedule] | None,
    rules: Rules = UNDATED,
) -> tuple[Settings, Mapping[str, Decimal]]:
    """The room and pounds a buy of `day` was sized with; a day with no rate kept raises."""
    if capitals is not None:
        room = replace(room, capital=capitals[max(d for d in capitals if d <= day)])
    if fees is not None:
        room = replace(room, fees=fees[max(d for d in fees if d <= day)])
    elif day < rules.tiered:
        room = replace(room, fees={**(room.fees or orders.FEES), **_LONDON})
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
        order = orders.size(decision, line, price, fx, orders.five_room(room, decision.day), held)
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
    return _zoo_stop(f, line, level, stops, rules)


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
    return _zoo_stop(f, line, orders.zoo_level(line, seen[-1].close, seen), stops, rules)


def _zoo_stop(
    f: Fill, line: Line, wide: Decimal, stops: Mapping[str, Decimal], rules: Rules
) -> list[Mismatch]:
    """A zoo buy's stop: as sent (`wide`, 2 ATR; before its day the floor under its fill), or
    where the stop pass then moves it under the fill (restop._level)."""
    sent = wide if f.day >= rules.zoo_atr else orders.stop_under(line, f.price)
    level, due = _first(f, stops), (sent, restop._level(f.order_id, line, f.price, sent))
    return [] if level is None or level in due else _differs(f, "stop", level, sent)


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
        x
        for i, on in zip(range(len(bars)), days, strict=True)
        if bars[i].day > f.day and (seen := bars[: i + 1])
        for x in _levels(f, line, seen, on, floor, rules)
    }
    return [] if kept in reached else _differs(f, "stop move", kept, max(reached, default=floor))


def _levels(
    f: Fill, line: Line, seen: Sequence[Bar], on: date, floor: Decimal, rules: Rules
) -> list[Decimal]:
    """What a session's stop may be: the level over the floor of the chandelier (before
    `rules.grid`, as its day set it, unrounded) and of the lock, the floor alone if neither."""
    trail = restop.chandelier(line, seen, f.day)
    if on < rules.grid and trail is not None:
        trail = restop.trailed(line, seen, f.day)
    return [max(x for x in (floor, trail, _lock(f, seen, on, rules)) if x)]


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
    """THE COMMAND: the desk's ledger replayed from the saved store; 1 if any fill differs. It says
    how many of the buys a rule decided were judged in full."""
    now, data = datetime.now(UTC), Path(env["KESTREL2_DATA"])
    root = data / command.ROOT
    saved, _parked = keeper.saved(data, now.date(), TRADED)
    unjudged: list[str] = []
    fills = book.fills(root)
    found = replay(
        partial(intraday.session, data / keeper.HOT),
        saved,
        fills,
        book.levels(root),
        Settings(command.CAPITAL),
        command.rates(data, now.date()),
        read={c.order_id: c.bar_close for c in book.chains(root)},
        unjudged=unjudged,
        counted=book_parts2.counted(root),
        capitals=CAPITALS,
        kept=book.rates_kept(root),
        fees=SCHEDULES,
        rules=STOP_RULES,
        data=data,
    )
    buys = sum(map(_ruled, fills))
    #: a differing fill last: the job's record keeps the last line as the fault
    lines = [f"fill {i}: not judged, no decision bar or live price kept" for i in unjudged]
    told = "" if found else ", none differs"
    lines += [f"{buys - len(unjudged)} of {buys} buys judged{told}", *(m.words() for m in found)]
    print(*lines, sep="\n")  # noqa: T201 - the answer
    return int(bool(found))


if __name__ == "__main__":
    sys.exit(main())
