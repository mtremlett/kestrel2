"""simcity_world - one world's pretend broker, its desk's life, and its market opened by gaps."""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Collection, Mapping, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, time
from decimal import Decimal
from functools import partial
from hashlib import sha256
from itertools import pairwise
from pathlib import Path
from typing import Any, NamedTuple
from unittest.mock import patch

from desk import book, clearance, day, day_money, halt, kill, orders, paper, placing, placing_parts
from desk.broker import RANDOM_FAULTS, Crash, Fault, Fill, Pretend, Report
from desk.lines import YARDSTICK, Line
from desk.listing import Listing
from desk.orders import PAPER_LINES, Order, Sale, Settings, pennies
from desk.running_notes import RECOVERED, _note
from desk.running_parts import PUT_RIGHT, UNRESTED, recover
from desk.simcity_census import Census
from desk.simcity_night import Archive
from desk.simcity_night import _market as dealt
from desk.store import Bar
from desk.store_parts import upto

Rates = Mapping[str, Decimal]  #: the pounds per unit of each currency, every day of the night
Shares = Mapping[str, int]  #: each line's shares held

FAULTY = 4  #: of the orders at the broker's door, one in so many finds a fault waiting
NOT_DONE = "nothing put right"
RESTART = "the desk dies mid-send and is started again"


class _Counted(Pretend):
    """One world's pretend broker: one in FAULTY orders finds a seeded fault waiting, counted."""

    def __init__(self, archive: Archive, seed: int) -> None:
        super().__init__(archive, {})
        self._seed, self.met, self.buys = seed, Counter[Fault | None](), 0  #: buys reached the door
        self.quiet, self.hit = False, Counter[tuple[str, Fault | None]]()  #: quiet: none random
        self._nth, self.bought = Counter[tuple[str, date | None]](), Counter[str]()  #: by day, line

    def place(self, order: Order | Sale) -> Report:
        self.buys += isinstance(order, Order)
        self.bought[order.line.symbol] += isinstance(order, Order)
        self._nth[at := (order.line.symbol, self._day)] += 1  #: a fault: seed, day, line, count
        deal = int.from_bytes(sha256(f"{self._seed}/{at}/{self._nth[at]}".encode()).digest())
        if deal % FAULTY == 0 and not self.quiet:
            self._faults[order.line.symbol] = RANDOM_FAULTS[deal // FAULTY % len(RANDOM_FAULTS)]
        waiting = self._faults.get(order.line.symbol)
        try:
            return super().place(order)
        finally:  #: counted, in all and by line, however the order ended, an error raised too
            self.met[met := None if order.line.symbol in self._faults else waiting] += 1
            self.hit[order.line.symbol, met] += 1

    def plant(self, symbols: Collection[str], fault: Fault | None) -> None:
        """Each line's next order meets the fault; None leaves no fault waiting on any line."""
        self._faults = {**self._faults, **dict.fromkeys(symbols, fault)} if fault else {}

    def reopen(self, on: date, market: Archive) -> None:
        """The market's bars for the day as the world has made them again."""
        self._bars |= {(x.symbol, on): b for x, bs in market.items() for b in bs if b.day == on}

    def retest(self, symbol: str, on: date) -> None:
        """The day's bar as the world made it again is tried against the line's resting stop."""
        self._test(symbol, self._bars.get((symbol, on)))


class _Life:
    """One desk's life in one world: its market, its broker, and its promises kept or not."""

    def __init__(
        self,
        desk: Path,
        archive: Archive,
        room: Settings,
        rates: Rates,
        seed: int,
        census: Census,
        planted: str = "",
    ) -> None:
        self.desk, self.room, self.rates, self.seed, self.census = desk, room, rates, seed, census
        self.rng = random.Random(seed)  # noqa: S311 - a repeatable draw, not a secret
        self.market = _market(archive, self.rng)
        self.pretend = _Counted(self.market, seed)
        self.began = self.market[YARDSTICK][0].day if YARDSTICK in self.market else date.min
        self.left = {x.symbol for x, bars in self.market.items() if bars[0].day > self.began}
        self.records, self.deaths, self.trips = list[day.Record](), 0, 0
        self.caused = list[str]()  #: each day's: the faults its lines apart met, else its scenario
        self.open = tuple[Planted, ...]()  #: each planted fault's record, open until it is mended
        self.kept, self.done, self.held = dict[str, bool](), set[str](), set[str]()
        self.owing = set[str]()  #: scenarios drawn, not lived yet: owed until lived
        self.planted = planted  #: a weekend's deliberate break: the promise's name, made wrong
        self.stopped = ""  #: the day the desk said it could not go on, and its words
        self.morn = self.lies()  #: how each line lay as the last morning ended, or at first

    def lies(self) -> dict[str, tuple[object, ...]]:
        """HOW EACH NAME LIES, a line's or a stranger's: its shares, each side's resting stop, its
        bars and its rate. What is changed of it before the day runs is a scenario's touch."""
        door, lines = self.pretend, {x.symbol: x for x in self.market}
        held, own, zoo = dict(door.holdings()), door.resting_stops(), door.resting_stops(True)
        lie = {s: (held.get(s), own.get(s), zoo.get(s)) for s in {*lines, *held, *own, *zoo}}
        priced = {s: (self.market[x], self.rates.get(x.currency)) for s, x in lines.items()}
        return {s: (*at, priced.get(s)) for s, at in lie.items()}

    def begun(self, on: date) -> list[Line]:
        """The lines with a bar before the day, by name: the only lines a scenario may choose."""
        return sorted(
            (x for x, bars in self.market.items() if bars[0].day < on), key=lambda x: x.symbol
        )

    def settle(self, scenario: str, ran: bool) -> None:
        """A drawn scenario lived is done; one that could not run today stays owed."""
        self.done |= {scenario} if ran else set()
        self.owing = self.owing - {scenario} if ran else self.owing | {scenario}

    def promise(self, words: str, kept: bool) -> None:
        self.kept[words] = kept and self.kept.get(words, True)

    def attempt(self, on: date) -> day.Record:
        """The desk's day alone, from the data saved by its end: no promise is judged on it."""
        saved = {x: list(bs[: upto(bs, on)]) for x, bs in self.market.items() if bs[0].day < on}
        return self._run(saved, on)

    def live(self, on: date) -> day.Record:
        """One day whole, and its record."""
        scenario, door = self.census.scenario, self.pretend
        buys, hit, lay = door.bought.copy(), door.hit.copy(), self.lies()
        record = self.attempt(on)
        end = datetime.combine(on, time.max, UTC)  #: the day lived, its operator lifts a gap halt
        called = [h for h in halt.in_force(self.desk) if h.by == halt.GAP_CALLER]
        gaps = " ".join(h.why.partition(":")[0] + "-" for h in called)  #: the halted sales' ids
        for h in called:
            halt.lift(self.desk, h, max(h.at, end), "the gap is lived through", halt.OPERATOR)
        self.census.now(scenario)
        adopted = book.adopted(self.desk, on)  #: lines where it took in a stranger's position
        odd = {m for m in record.mismatches if not day_money.is_owed(m)} - adopted
        quiet = not any(door.bought[name] > buys[name] for name in odd)
        self.promise("nothing is bought on a line the book is not the broker's on", quiet)
        held, mine, stopped = book.positions(self.desk), dict(door.holdings()), dict(door.stops())
        alien = [f for f in book.fills(self.desk) if orders.strategy_of(f.order_id) == "stranger"]
        #: a line with a stranger's shares not sold is none of the desk's
        own = sum(sum(f.quantity for f in alien if f.symbol == s) <= 0 for s in held)
        self.promise(f"never more than {PAPER_LINES} lines are held", own <= PAPER_LINES)
        new, most = entered(book.fills(self.desk), on), self.room.new_lines
        self.promise(f"never more than {most} new lines are entered in a day", len(new) <= most)
        self.promise("no order is left working at a day's end", not self.pretend.working())
        bare = {*held} - {*stopped} - {*record.mismatches}
        self.promise("a line held with no stop at the broker is named that day", not bare)
        told = {b.reason.partition(":")[0] for b in halt.morning(self.desk, on)[halt.Blocker.BOOK]}
        untold = {s for s, n in held.items() if s not in stopped and mine.get(s) == n} - told
        self.promise("a line held with no stop is on that day's list, with its stop", not untold)
        named = odd and held == stopped == mine
        self.promise("no line is named on a day the book is the broker's", not named)
        apart = {m.partition(":")[0] for m in record.mismatches}
        #: every fill is read before the two are compared: no fault, price or rate brings shares
        moved = {s for s in apart if s in adopted or held.get(s) != mine.get(s)}
        from desk.simcity import DAY

        drawn = "" if (scenario or DAY) == DAY else scenario or ""
        part = {s: slice(1 if s in moved else None) for s in apart}  #: its shares alone, or any
        its = {s: drawn for s, n in part.items() if lay.get(s, ())[n] != self.morn.get(s, ())[n]}
        met = {(s, f.name) for s, f in door.hit - hit if f and (s in apart - moved or not apart)}
        whole = drawn if not apart or any(its.values()) else ""  #: the day's, with no fault met
        itself = ", ".join(sorted({f for _, f in met})) or whole
        own_cause = {s: ", ".join(sorted(f for x, f in met if x == s)) or its.get(s) for s in apart}
        self.open += tuple(Planted(k, s, on) for s, k in sorted(own_cause.items()) if k)
        blocked = {s for _, s, _ in self.open if (s, on) not in door._bars or f"-{s}-" in gaps}
        self.open, kept = carried(self.open, on, apart, blocked)
        kept = excused(kept, {s for s in apart if not own_cause[s]}, held, mine)
        cause = (itself or kept) if kept or all(own_cause.values()) else ""  #: none left out
        self.caused.append(cause or (DAY if drawn else scenario or ""))  #: none: a plain day's
        self.records.append(record)
        return record

    def _run(self, saved: Archive, on: date) -> day.Record:
        try:
            return day.run(self.desk, saved, self.pretend, self.room, on, self.rates, True)
        except Crash:  #: the desk died mid-send: it is started again, and runs the same day
            self.deaths += 1
            self.census.now(RESTART)
            return self._run(saved, on)


class _Wire:
    """The gateway's wire answered by the pretend broker: what is read, rested and cancelled."""

    def __init__(self, life: _Life) -> None:
        self.pretend, cent = life.pretend, ((Decimal(0), Decimal("0.01")),)
        numbered, self.old = enumerate(life.market, 1), set[tuple[str, int]]()
        self.listed = {x.symbol: Listing(x, str(n), "SMART", 1, cent) for n, x in numbered}

    def account(self, *_: object) -> paper.Account:
        stops = list[paper.Resting]()
        for client in (paper.DESK, paper.ZOO_CLIENT):
            for symbol, stop in self.pretend._side(client == paper.ZOO_CLIENT).items():
                n, shares = self.listed[symbol].contract, Decimal(stop.shares)
                who = (f"{client}-{n}", n, str(client), "SIM", symbol, "SELL", shares, "STP", n)
                stops.append(paper.Resting(*who, stop.order_id, "Submitted", shares, stop.level))
        held = [(self.listed[s].line.currency, s, n) for s, n in self.pretend.holdings() if n]
        rows = (paper.Holding("SIM", s, "STK", money, Decimal(n)) for money, s, n in held)
        return paper.Account(tuple(rows), tuple(stops))

    def rest(self, _w: Any, _s: Any, x: Listing, due: placing.Stop, by: paper.Door) -> None:
        symbol, zoo = x.line.symbol, by.client == paper.ZOO_CLIENT
        side = self.pretend._side(zoo)
        old = side.pop(symbol, None)  #: this broker holds one a side: the other waits its cancel
        try:
            self.pretend.put_stop_back(symbol, due.level, zoo, int(due.shares))
        except ValueError:  #: the new one refused, the old still rests
            side.update({symbol: old} if old else {})
            raise
        self.old |= {(x.contract, by.client)} if old else set()

    def cancel(self, _w: Any, _s: Any, ns: Collection[str], by: paper.Door) -> dict[str, str]:
        said, side = dict[str, str](), self.pretend._side(by.client == paper.ZOO_CLIENT)
        for symbol, x in ((s, x) for s, x in self.listed.items() if x.contract in ns):
            ended = (x.contract, by.client) in self.old or bool(side.pop(symbol, None))
            self.old.discard((x.contract, by.client))
            said[x.contract] = "Cancelled" if ended else "135: no such order"
        return said


def entered(fills: Sequence[Fill], on: date) -> set[str]:
    """The lines the desk newly entered on the day, by its own ledger and not by the gate's count:
    bought by the desk (no stranger's shares) with none of its side's held before the day."""
    before, bought = Counter[str](), set[str]()
    for f in (f for f in fills if book.kind(f.order_id) == "desk"):
        before[f.symbol] += f.quantity * (f.day < on)
        if f.day == on and f.quantity > 0 and orders.strategy_of(f.order_id) != "stranger":
            bought.add(f.symbol)
    return {s for s in bought if not before[s]}


class Planted(NamedTuple):
    """One planted fault or scenario on its line: what it was, and the day it was met."""

    kind: str
    line: str
    met: date


def carried(
    planted: tuple[Planted, ...], on: date, apart: Collection[str], blocked: Collection[str]
) -> tuple[tuple[Planted, ...], str]:
    """THE RECORDS STILL OPEN on the day, met or blocked (no bar, its halt), and their cause: their
    kinds, only when every line apart has one; else none, and the day is unplanted."""
    still = tuple(p for p in planted if p.met >= on or p.line in blocked)
    kinds = sorted({p.kind for p in still if p.line in apart})
    covered = bool(apart) and {*apart} <= {p.line for p in still}
    return still, ", ".join(kinds) if covered else ""


def excused(kept: str, apart: Collection[str], held: Shares, theirs: Shares) -> str:
    """The open records' cause, kept, only while each line apart has the broker's shares."""
    return kept if all(held.get(s) == theirs.get(s) for s in apart) else ""


def morning(life: _Life, on: date) -> None:
    """The market opens; after a day apart the desk's next step puts right what it can first."""
    life.pretend.open(on)
    if life.records and life.records[-1].mismatches:
        scenario = life.census.scenario
        said = put_right(life, on)
        life.census.now(scenario)
        refused = any(UNRESTED in words or words.startswith(NOT_DONE) for words in said)
        life.promise("what the morning's repair is asked to put right it puts right", not refused)
    life.morn = life.lies()


def put_right(life: _Life, on: date) -> tuple[str, ...]:
    """THE MORNING AFTER A DAY APART, as live (running._clean), by its own recover, wire _Wire."""
    root, w, door = life.desk, _Wire(life), paper.Door(paper.DESK)
    at, lines, own = datetime.combine(on, time(7), UTC), tuple(life.market), book.positions(root)
    life.census.now(None)  #: the live desk's daily rehearsal of the switch: no scenario's
    try:
        _ = kill.drilled(root, on) or kill.drill(root, at)
    except kill.Failed as broke:  #: undrilled, the live desk does nothing that day, and says so
        _note(root, at, RECOVERED, f"{NOT_DONE}: {broke}")
        return (f"{NOT_DONE}: {broke}",)
    life.census.now(life.caused[-1])  #: `live` keeps a cause beside every record
    if not clearance.differences(w.account(), w.listed, own, lines, door, owners=book.owners(root)):
        return ()
    collect = partial(book.collect, root, life.pretend, lines, life.room)
    with (
        patch.multiple(paper, read=w.account, dial=lambda talk, *_: talk(None, None)),
        patch.object(placing, "_rest", w.rest),
        patch.object(placing_parts, "cancel", w.cancel),
    ):
        broker = placing.Paper(w.listed, root, lambda: at, door)
        did = recover(root, broker, w.listed, on, door, collect)
        did += (f"{NOT_DONE}: two stops rest on {sorted(w.old)}",) if w.old else ()
        collect()  #: and the account is checked again, as live: a line said mended must be
        now, whose = book.positions(root), book.owners(root)
        found = clearance.differences(w.account(), w.listed, now, lines, door, owners=whose)
        said = {words.split()[0] for words in did if " left under one " in words}
        did += tuple(f"{NOT_DONE}: {f}" for f in found if clearance.line_of(f) in said)
        if did:
            _note(root, at, RECOVERED, PUT_RIGHT.format("; ".join(did)))
    return did


def history(bars: Sequence[Bar]) -> list[Decimal]:
    """The line's own gaps in the saved days: each open over the close before it."""
    return [b.open / a.close for a, b in pairwise(bars)]


def _market(archive: Archive, rng: random.Random) -> dict[Line, tuple[Bar, ...]]:
    """A WORLD'S MARKET with overnight gaps: the days dealt again (simcity_night), each but a line's
    first opened off the close before by a gap from its own history, by a copy of the draw."""
    market, draw = dealt(archive, rng), random.Random()  # noqa: S311 - a repeatable draw
    draw.setstate(rng.getstate())
    for line, bars in market.items():
        gaps = history(archive[line])
        for at in range(1, len(bars)):
            if gaps[: at - 1]:
                start = pennies(bars[at - 1].close * draw.choice(gaps[: at - 1]))
                bars = (*bars[:at], widen(bars[at], start), *bars[at + 1 :])
        market[line] = tuple(bars)
    return market


def widen(bar: Bar, start: Decimal) -> Bar:
    """The bar opened at start, its range stretched to hold the open."""
    return replace(bar, open=start, high=max(bar.high, start), low=min(bar.low, start))
