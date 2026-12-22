"""simcity - SIMCITY. ONE COMMAND lives the desk's day through a hundred seeded worlds of the saved
data at the pretend broker, and writes one record of the night. A WORLD is the saved lines on their
own days, months dealt again by the world's number, which also deals the faults and mishaps a real
desk meets. THE CENSUS names each part of the money path with the scenarios that ran it; a part
none ran, or a promise broken, turns the night red."""

from __future__ import annotations

import csv
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, localcontext
from itertools import repeat
from multiprocessing import get_context
from pathlib import Path
from random import Random
from shutil import rmtree
from types import ModuleType

from desk import (
    book,
    book_fills,
    broker,
    day,
    incidents,
    intraday,
    kill,
    orders,
    simcity_incidents,
    strategy,
)
from desk.broker import RANDOM_FAULTS, Fault, Pretend, Report
from desk.lines import Line
from desk.orders import Order, Sale, Settings
from desk.simcity_census import Census
from desk.simcity_checks import THROUGH as THROUGH
from desk.simcity_checks import _stops as _stops
from desk.simcity_checks import _through as _through
from desk.simcity_checks import _told as _told
from desk.simcity_night import (
    MONTH,
    Archive,
    Finding,
    Night,
    _behind,
    _gapped,
    _killed,
    begun,
    ended,
)
from desk.simcity_world import RESTART as RESTART
from desk.simcity_world import Rates as Rates
from desk.simcity_world import _Counted as _Counted
from desk.simcity_world import _Life as _Life
from desk.simcity_world import _market as _market
from desk.simcity_world import history as history
from desk.strategy import Action

__all__ = ["MONTH", "Archive", "Night", "_gapped"]  #: given on from simcity_night, 2

NIGHTS = "simcity.csv"
HEADER = (
    *("at", "verdict", "worlds", "days", "clean", *(fault.name.lower() for fault in RANDOM_FAULTS)),
    *("deaths", "withheld", "trips", "profit", "market", "idle", "bare", "broken"),
)
#: THE MONEY PATH: the modules an order travels through, from a rule's decision to the record.
PATH: tuple[ModuleType, ...] = (strategy, orders, broker, book, book_fills, day, kill)
WORLDS = range(100)  #: a night's worlds, each named by the number that seeds its every draw
EVENTFUL = 8  #: of the mornings a desk is fit for it, one in so many has something done to it
FORGOTTEN = 8  #: of the stops cancelled by hand, one in so many is never put back
RULES = "the rules alone, on all the data"
DAY = "a day of the desk"
FAULTS = "the broker's faults"
BEHIND = "a position appears behind the desk's back"
UNSTOPPED = "a stop is cancelled by hand"
GAPPED = "every line opens at its low"
STOPS = "a stop is moved and a sale is weighed against the gap limit"
KILLED = "the kill switch is pulled, released and drilled"
NO_FAULT = "book not the broker's on a day with no fault planted"
RECKONING, TRIPS = "the night's reckoning", "the round trips are told"
AT_REST = "no order is left working at a day's end"  #: the load drill judges it by the next market


def _unstopped(life: _Life, on: date) -> None:
    """The stop under a holding of the seed's choosing is cancelled by hand, and put back after
    the day's record if the same shares are still held; one time in FORGOTTEN it never is, never
    the world's first, so every world that loses a stop lives its putting back (the census)."""
    held, first = life.rng.choice(life.pretend.stops()), UNSTOPPED not in life.done
    life.done.add(UNSTOPPED)
    put_back = life.pretend.lose_stop(held[0])
    life.live(on)
    if (life.rng.randrange(FORGOTTEN) or first) and held in life.pretend.holdings():
        put_back()


Event = incidents.Event
EVENTS: tuple[Event, ...] = (
    *incidents.DRAWN[:1],  #: the keeper's stale one is drawn first
    (BEHIND, _behind),
    (UNSTOPPED, _unstopped),
    (GAPPED, _gapped),
    (KILLED, _killed),
    (THROUGH, _through),
    *incidents.DRAWN[1:],
    (simcity_incidents.OLD, simcity_incidents.old_records),
    (simcity_incidents.UNDEFINED, simcity_incidents.undefined_line),
    (simcity_incidents.LINK_LOST, simcity_incidents.link_lost),
    *simcity_incidents.DATA_EVENTS,
)

MORNINGS = (
    incidents.LONE,
    (simcity_incidents.NEVER, simcity_incidents.never_refreshed),
    (simcity_incidents.SLOW_REASON, simcity_incidents.slow_reason),
    (simcity_incidents.SHUT_WAIT, simcity_incidents.shut_wait),
    (simcity_incidents.SLOW_STEP, simcity_incidents.slow_step),
    (simcity_incidents.ONE_READ, simcity_incidents.one_read),
    (simcity_incidents.AUDIT_WAIT, simcity_incidents.audit_waits),
    (simcity_incidents.ID_FREED, simcity_incidents.client_id_kept),
    (simcity_incidents.GAPPED_LINE, simcity_incidents.gapped_line),
    (simcity_incidents.NO_LINE, simcity_incidents.no_plain_line),
    (simcity_incidents.REFUSED_CANCEL, simcity_incidents.refused_cancel),
    (simcity_incidents.SIZED_STOP, simcity_incidents.sized_stop),
    (simcity_incidents.ROUND_LOCK, simcity_incidents.round_beside_lock),
)


def run(
    root: Path,
    archive: Archive,
    room: Settings,
    rates: Rates,
    at: datetime,
    worlds: Sequence[int] = WORLDS,
    planted: str = "",
    cores: int = 1,
) -> Night:
    """THE ONE COMMAND. In each world a desk that holds nothing lives every session of the
    archive after the yardstick's first, on a book of its own thrown away; the night's one
    record is added to those kept under root, dated at, and given back. Red or green, it is
    kept. worlds are the numbers of the worlds to live: one alone is that world again. A world
    in which the desk refuses to go on ends there, and is a promise broken.
    planted: the gap promise made wrong, for a weekend's break. cores: spawned processes."""
    if at.utcoffset() != timedelta(0):
        raise ValueError(f"SimCity's night at {at}: not a time in UTC")
    path, rows = root / NIGHTS, [list(HEADER)]
    if path.exists():
        with path.open(newline="", encoding="utf-8") as kept:
            rows = list(csv.reader(kept))
        if rows[:1] != [list(HEADER)]:
            raise ValueError(f"{path}: not SimCity's nights")
    accounts, seed = list[Account](), None
    nights = begun(root, at, worlds)
    try:
        if cores > 1:
            folders = [root / "worlds" / str(s) for s in worlds]
            args = (folders, *(repeat(x) for x in (archive, room, rates)), worlds, repeat(planted))
            with ProcessPoolExecutor(cores, mp_context=get_context("spawn")) as pool:
                accounts = list(pool.map(live_world, *args))
        else:
            for seed in worlds:
                folder = root / "worlds" / str(seed)
                accounts.append(live_world(folder, archive, room, rates, seed, planted))
        made = night(at, accounts, archive)
    except Exception as died:
        died.add_note(f"SimCity's night died with world {seed} being lived (None: none yet)")
        raise
    made = ended(root, at, nights, made, str(worlds))
    book._write(path, [*rows, _row(made)])
    return made


@dataclass(frozen=True)
class Account:
    """ONE WORLD'S PLAIN ACCOUNT OF ITSELF: all the night asks of it, with its own census, and
    nothing that cannot be carried whole between processes."""

    seed: int
    records: tuple[day.Record, ...]
    caused: tuple[str, ...]
    met: Counter[Fault | None]
    deaths: int
    trips: int
    kept: Mapping[str, bool]
    done: frozenset[str]
    owing: tuple[str, ...]
    held: frozenset[str]
    left: frozenset[str]
    stopped: str
    ran: Mapping[str, frozenset[str]]  #: each part of the money path, and what ran it here


def live_world(
    folder: Path,
    archive: Archive,
    room: Settings,
    rates: Rates,
    seed: int,
    planted: str = "",
) -> Account:
    """One world lived from its seed alone, under folder (kept, emptied as the world starts),
    on a census of its own, and its account."""
    if folder.exists():
        rmtree(folder)  #: a leftover that cannot go fails loudly, naming its path
    folder.mkdir(parents=True)
    census = Census(PATH)  #: the making of a world is SimCity's own work, and no scenario's
    life = _Life(folder, archive, room, rates, seed, census, planted)
    try:
        try:
            _live(life)
        except ValueError as refusal:  #: the desk's own word that it cannot go on
            life.stopped = f"on day {len(life.records) + 1}, saying: {refusal}"
        census.now(RECKONING)
        _long_only(life)
    finally:
        census.now(None)
    return Account(
        seed,
        tuple(life.records),
        tuple(life.caused),
        life.pretend.met,
        life.deaths,
        life.trips,
        life.kept,
        frozenset(life.done),
        tuple(sorted(life.owing)),
        frozenset(life.held),
        frozenset(life.left),
        life.stopped,
        {part: frozenset(ran) for part, ran in census.ran.items()},
    )


@dataclass(frozen=True)
class Drill:
    """What the load drill came to: the zoo rules it asked, the lines it asked them of, the
    orders answered late and each promise broken, by name."""

    rules: tuple[str, ...]
    lines: tuple[str, ...]
    late: int
    broken: tuple[str, ...]


class _Late(_Counted):
    """The pretend broker with no drawn fault: each line's first order is answered working and
    fills at the open of that line's next market (Pretend's lagging)."""

    def __init__(self, archive: Archive, rng: Random) -> None:
        super().__init__(archive, rng)
        self._lagging = {line.symbol for line in archive}
        self.late, self.line_of = 0, dict[str, str]()

    def place(self, order: Order | Sale) -> Report:
        self.bought[order.line.symbol] += isinstance(order, Order)
        report = Pretend.place(self, order)
        self.late += order.order_id in self.working()
        self.line_of[order.order_id] = order.line.symbol
        return report


def load_drill(
    root: Path, archive: Archive, room: Settings, rates: Rates, planted: bool = False
) -> Drill:
    """THE LOAD DRILL (root-blocker 237): one world lived under root in which every line's first
    order is answered late. Every daily zoo rule is asked of every line over the world's days; the
    desk's own zoo round sends orders for its zoo lines alone. An order waiting for its line's next
    market is expected; one still resting after it is named.
    planted: the line of the first late order is halted, so that order never fills."""
    life = _Life(root, archive, room, rates, 0, Census(PATH))
    life.pretend = broker_ = _Late(life.market, life.rng)
    unfilled = _late_world(life, broker_, planted)
    asked = _ask_zoo(life.market)
    _long_only(life)
    broken = [words for words, kept in life.kept.items() if not kept and words != AT_REST]
    rules, lines = ({pair[at] for pair in asked} for at in (0, 1))
    return Drill(tuple(sorted(rules)), tuple(sorted(lines)), broker_.late, (*broken, *unfilled))


def _late_world(life: _Life, late: _Late, planted: bool) -> list[str]:
    """The drill's world lived day by day; each order still resting after its line's next market
    is named."""
    waiting, unfilled = dict[str, str](), list[str]()  #: waiting: order id to its line
    for on in sorted({b.day for bs in life.market.values() for b in bs if b.day > life.began}):
        late.open(on)
        traded = {line.symbol for line, bars in life.market.items() if on in {b.day for b in bars}}
        for order_id in [o for o, symbol in waiting.items() if symbol in traded]:
            del waiting[order_id]
            if order_id in late.working():
                unfilled.append(f"{order_id}: still resting after its line's next market, {on}")
        try:
            life.live(on)
        except ValueError as refusal:  #: the desk's own word that it cannot go on
            return [*unfilled, f"the desk stops on {on}, saying: {refusal}"]
        for order_id in set(late.working()) - waiting.keys():
            waiting[order_id] = late.line_of[order_id]
            if planted:
                late.halt(waiting[order_id])
                planted = False
    return unfilled


def _ask_zoo(market: Archive) -> set[tuple[str, str]]:
    """Every daily zoo rule asked of every line over its days, each pair asked."""
    with localcontext(strategy.ARITHMETIC):
        for name, rule in intraday.ZOO_DAILY.items():
            for line, bars in market.items():
                strategy._run(name, rule(), line.symbol, bars, False, None)
    return {(name, line.symbol) for name in intraday.ZOO_DAILY for line in market}


def _row(night: Night) -> tuple[object, ...]:
    """The night's one line of the nights kept."""
    said = ("; ".join(names) for names in (night.idle, night.bare, night.broken))
    money = (night.deaths, night.withheld, night.trips, night.profit, night.market)
    head = (night.at.isoformat(), "GREEN" if night.green else "RED", night.worlds, night.days)
    return (*head, *night.met.values(), *money, *said)


def _plain(life: _Life, on: date) -> None:
    """A day with no scenario; on the weekend's break of the book's agreement, a share no
    scenario put there is at the broker first, so the book is not the broker's."""
    if life.planted == NO_FAULT:
        life.pretend.inject(life.begun(on)[0].symbol, 1)
    life.live(on)


def _live(life: _Life) -> None:
    """The life, day by day, and its reckoning; on one in EVENTFUL mornings, a thing is done."""
    census, pretend, todo = life.census, life.pretend, list[Event]()
    for on in sorted({b.day for bs in life.market.values() for b in bs if b.day > life.began}):
        census.now(DAY)
        pretend.open(on)
        fit = life.records and not life.records[-1].mismatches and pretend.stops()
        if fit and STOPS not in life.done:
            census.now(STOPS)
            _stops(life)
            life.done.add(STOPS)
            census.now(DAY)
        weekend = life.planted and THROUGH not in life.done  #: the break waits for no draw
        if fit and (weekend or life.rng.randrange(EVENTFUL) == 0):
            todo = todo or life.rng.sample(EVENTS, len(EVENTS))
            scenario, happen = (THROUGH, _through) if weekend else todo.pop()
            census.now(scenario)
            ran = happen(life, on) is not False  #: False: it could not run today, still owed
            todo += [] if ran else [(scenario, happen)]
            life.settle(scenario, ran)
        elif owed := [e for e in MORNINGS if e[0] not in life.done]:  #: once each, plain morning
            census.now(owed[0][0])
            ran = owed[0][1](life, on) is not False  #: False: not set up today, still owed
            life.done |= {owed[0][0]} if ran else set()
        else:
            _plain(life, on)
    census.now(RECKONING)
    records, fills, reached = life.records, book.fills(life.desk), pretend.submitted()
    plain = [record for record in records if record.profit is not None]
    last, worth = (plain[-1].day, plain[-1].worth) if plain else (date.min, Decimal(0))
    cash, costs = book.dealt(life.desk, life.market, last, date.min, 0)
    profit = sum((record.profit or 0 for record in plain), Decimal(0))
    near = abs(profit - (worth + cash - costs.total)) <= len(plain) * Decimal("0.005")
    life.promise("the days' profits add up to the ledger's", near)
    theirs = tuple(f for f in fills if not f.execution_id.startswith("stranger-"))
    life.promise("the ledger is the broker's own fills", theirs == pretend.fills())
    life.promise("no order reached the broker twice", len(set(reached)) == len(reached))
    bars = {(line.symbol, bar.day): bar for line, days in life.market.items() for bar in days}
    ranged = (bars[f.symbol, f.day].low <= f.price <= bars[f.symbol, f.day].high for f in theirs)
    life.promise("every fill is inside its day's range in its world", all(ranged))
    census.now(TRIPS)
    trips = book.round_trips(life.desk, life.market)
    shut = _shut(life.desk, life.market, trips, fills)
    life.promise("the round trips close every share the fills sold", shut)
    life.trips = len(trips)
    life.promise("each trade is told, its profit by line and days adding up", _told(life, trips))
    cash, costs = book.dealt(life.desk, life.market, date.max, date.min, 0)
    kind = book.conformance_cost(life.desk, life.market)
    life.promise("the conformance cost is cash less costs", kind == cash - costs.total)
    life.held = {orders.strategy_of(fill.order_id) for fill in fills if fill.quantity > 0}


def _long_only(life: _Life) -> None:
    """The desk is long only: no line is ever held short at the pretend broker, each named."""
    life.promise("the broker never holds a line short", not life.pretend.shorted())
    for symbol in life.pretend.shorted():
        life.promise(f"the broker held {symbol} short", False)


def _shut(
    root: Path, lines: Iterable[Line], trips: Iterable[book.RoundTrip], fills: Sequence[broker.Fill]
) -> bool:
    """The trips close every share the fills sold, but for those a fill owed its rate leaves out
    (book._rate_owed: no trip until the rate is kept, never a guess): at most that fill's shares
    on either leg, so with none owed every share is closed."""
    owed = set(book._rate_owed(root, lines))
    left = sum(-f.quantity for f in fills if f.quantity < 0) - sum(-t.sell.quantity for t in trips)
    return 0 <= left <= sum(abs(f.quantity) for f in fills if f.execution_id in owed)


def night(at: datetime, lives: Sequence[Account], archive: Archive) -> Night:
    """What the worlds' accounts came to, beside no night before: a promise broken is named
    once, with its worlds."""
    census = Census(PATH)
    census.now(RULES)
    try:
        alone = strategy.decide({line.symbol: bars for line, bars in archive.items()})
    finally:
        census.now(None)
    records = [record for life in lives for record in life.records]
    plain = [record for record in records if record.profit is not None]
    met = {f: sum(x.met[f] for x in lives) for f in (None, *RANDOM_FAULTS)}
    ran = {
        part: tuple(sorted(scenarios.union(*(life.ran[part] for life in lives))))
        for part, scenarios in census.ran.items()
    }
    ran |= {f"broker.Fault.{f.name}": (FAULTS,) if met[f] else () for f in RANDOM_FAULTS}
    broke: dict[str, list[int]] = {}
    for life in lives:
        for words in (words for words, kept in life.kept.items() if not kept):
            broke.setdefault(words, []).append(life.seed)
    broken = [f"{words} (in {len(w)} worlds, the first world {w[0]})" for words, w in broke.items()]
    if owed := [life.seed for life in lives if THROUGH in life.owing]:
        broken.append(
            f"the gap is owed, never lived, at the end of {len(owed)} worlds, the first {owed[0]}"
        )
    if halt := [f"world {life.seed} {life.stopped}" for life in lives if life.stopped]:
        broken.append(f"the desk stops on no day (in {len(halt)} worlds, the first {halt[0]})")
    asked = {(decision.strategy, decision.action) for decision in alone}
    if not {(r, to) for r in strategy.STRATEGIES for to in (Action.BUY, Action.SELL)} <= asked:
        broken.append("every rule asks to buy and to sell somewhere in the saved data")
    rows = _rows(lives, broke)
    broken += [
        f"{k} ({f.count} days, first world {f.first})" for k, f in rows.items() if k == NO_FAULT
    ]
    done = set().union(*(life.done for life in lives))
    broken += [f"never happened: {scenario}" for scenario, _ in EVENTS if scenario not in done]
    idle = tuple(r for r in strategy.STRATEGIES if not any(r in life.held for life in lives))
    profit = sum((record.profit or Decimal(0) for record in plain), Decimal(0))
    market = sum((record.market for record in plain), Decimal(0))
    money = (len(records) - len(plain), sum(life.trips for life in lives), profit, market)
    left = tuple(sorted({symbol for life in lives for symbol in life.left}))
    weeks = {life.seed: tuple(r.clauses for r in life.records) for life in lives}
    head = (at, len(lives), len(records), met, sum(life.deaths for life in lives))
    return Night(*head, *money, idle, ran, tuple(broken), left, weeks, rows)


def _rows(lives: Sequence[Account], broke: Mapping[str, Sequence[int]]) -> dict[str, Finding]:
    """EVERY FINDING OF THE NIGHT AS A ROW, with its count and first world: each promise broken
    (in worlds), the days the book was not the broker's by what was done that day, the days left
    unlived at the world's end and the lines left out."""
    seen = {f"promise: {words}": (len(w), w[0], dict.fromkeys(w, 1)) for words, w in broke.items()}
    for life in lives:
        found = [f"unlived: {s}" for s in life.owing] + [f"left out: {s}" for s in life.left]
        found += ["the desk stops on no day"] * bool(life.stopped)
        left = ""  #: the cause of the apart days running up to this one: a fault leaves it so
        for record, cause in zip(life.records, life.caused, strict=True):
            if record.profit is None:
                left = cause if cause not in ("", DAY) else left
                found.append(f"book not the broker's, {left}" if left else NO_FAULT)
            else:
                left = ""
        for key in found:
            count, first, by = seen.get(key, (0, life.seed, {}))
            seen[key] = (count + 1, first, {**by, life.seed: by.get(life.seed, 0) + 1})
    return {key: Finding(*row) for key, row in seen.items()}


if __name__ == "__main__":
    from desk import simcitycmd

    raise SystemExit(simcitycmd.main())
