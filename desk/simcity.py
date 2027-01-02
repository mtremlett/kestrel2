"""simcity - SIMCITY. ONE COMMAND lives the desk's day through a hundred seeded worlds of the saved
data at the pretend broker, and writes one record of the night. A WORLD is the saved lines on their
own days, months dealt again by the world's number, which also deals the faults and mishaps a real
desk meets. THE CENSUS names each part of the money path with the scenarios that ran it; a part
none ran, or a promise broken, turns the night red."""

from __future__ import annotations

import csv
import logging
import random
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from concurrent.futures import Future, ProcessPoolExecutor
from contextlib import contextmanager
from copy import copy
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta
from decimal import Decimal
from inspect import signature
from multiprocessing import get_context
from pathlib import Path
from shutil import rmtree
from types import ModuleType
from typing import Any
from unittest.mock import patch

from desk import (
    book,
    book_fills,
    book_parts2,
    broker,
    day,
    day_parts,
    incidents,
    kill,
    orders,
    orders_size,
    simcity_incidents,
    strategy,
)
from desk.broker import RANDOM_FAULTS, Fault
from desk.lines import Line
from desk.orders import Settings
from desk.risk import AtRisk, Unrated
from desk.simcity_census import Census
from desk.simcity_checks import THROUGH as THROUGH
from desk.simcity_checks import _stops, _told
from desk.simcity_checks import _through as _through
from desk.simcity_night import (
    MONTH,
    Archive,
    Finding,
    Night,
    _behind,
    _gapped,
    _killed,
    alarms,
    begun,
    ended,
    mark,
    past,
)
from desk.simcity_world import RESTART as RESTART
from desk.simcity_world import Rates as Rates
from desk.simcity_world import _Life as _Life
from desk.simcity_world import _market as _market
from desk.simcity_world import history as history
from desk.simcity_world import morning as morning
from desk.strategy import Action

__all__ = ["MONTH", "Archive", "Night", "_gapped"]  #: given on from simcity_night, 2

NIGHTS = "simcity.csv"
BENIGN = {"PermissionError": PermissionError, "TimeoutError": TimeoutError}  #: no order's fault
HEADER = (
    *("at", "verdict", "worlds", "days", "clean", *(fault.name.lower() for fault in RANDOM_FAULTS)),
    *("deaths", "withheld", "trips", "profit", "market", "idle", "bare", "broken"),
)
#: THE MONEY PATH: the modules an order travels through, from a rule's decision to the record.
PATH: tuple[ModuleType, ...] = (strategy, orders, broker, book, book_fills, day, kill)
#: how a world's faults and things done are dealt: changed with that way, so no night is set
#: beside one dealt otherwise (RB-765); faults by seed, day and line's orders, the rest by day
DEALT = "seed, day, line's order count; things done by seed and day (RB-564)"
WORLDS = range(100)  #: a night's worlds, each named by the number that seeds its every draw
EVENTFUL = 8  #: of the mornings a desk is fit for it, one in so many has something done to it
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


def _unstopped(life: _Life, on: date) -> None:
    """A stop of the seed's choosing is cancelled by hand; the desk puts it back (put_right)."""
    life.done.add(UNSTOPPED)
    life.pretend.cancel_stop(life.rng.choice(life.pretend.stops())[0])
    life.live(on)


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
    (simcity_incidents.ROUND_LINK, simcity_incidents.round_link),
    (simcity_incidents.LIVE_WAIT, simcity_incidents.keeper_live_wait),
    (simcity_incidents.ROLL_WAIT, simcity_incidents.keeper_roll_wait),
    (simcity_incidents.DIED_NIGHT, simcity_incidents.died_night),
    (simcity_incidents.NO_ANSWER, simcity_incidents.phone_cut_off),
    (simcity_incidents.STRANDED, simcity_incidents.stranded),
    (simcity_incidents.PART_FILLED, simcity_incidents.part_filled),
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
    lived: list[Account] | None = None,
) -> Night:
    """THE ONE COMMAND. In each world a desk that holds nothing lives every session of the
    archive after the yardstick's first, on a book of its own thrown away; the night's one record,
    red or green, is added to those kept under root, dated at, and given back. worlds: the numbers
    of those to live. A world in which the desk refuses to go on ends there, a promise broken.
    planted: the gap promise made wrong. cores: processes. lived: given each account as it ends."""
    if at.utcoffset() != timedelta(0):
        raise ValueError(f"SimCity's night at {at}: not a time in UTC")
    path, rows = root / NIGHTS, [list(HEADER)]
    if path.exists():
        with path.open(newline="", encoding="utf-8") as kept:
            rows = list(csv.reader(kept))
        if rows[:1] != [list(HEADER)]:
            raise ValueError(f"{path}: not SimCity's nights")
    ends, seed = lived if lived is not None else list[Account](), None
    symbols = [line.symbol for line in archive]
    nights = begun(root, at, worlds, symbols)
    try:
        asks = [(root / "worlds" / str(s), archive, room, rates, s, planted) for s in worlds]
        accounts = _lives(cores, ends, asks)
        if dead := next((world for world in accounts if world.died), None):
            seed, kind = dead.seed, dead.died.partition(":")[0]
            raise dead.fault or BENIGN.get(kind, RuntimeError)(dead.died)
        made = night(at, accounts, archive)
    except Exception as died:
        died.add_note(f"SimCity's night died with world {seed} being lived (None: none yet)")
        raise
    held = {line.symbol: bars for line, bars in archive.items()}
    made = ended(root, at, nights, made, mark(worlds, symbols), DEALT, held)
    book._write(path, [*rows, _row(made)])
    return made


@dataclass(frozen=True)
class Account:
    """ONE WORLD'S PLAIN ACCOUNT OF ITSELF: all the night asks of it, with its own census, and
    nothing that cannot be carried whole between processes."""

    seed: int
    records: tuple[day.Record, ...] = ()
    caused: tuple[str, ...] = ()
    met: Counter[Fault | None] = field(default_factory=Counter)
    deaths: int = 0
    trips: int = 0
    kept: Mapping[str, bool] = field(default_factory=dict)
    done: frozenset[str] = frozenset()
    owing: tuple[str, ...] = ()
    held: frozenset[str] = frozenset()
    left: frozenset[str] = frozenset()
    stopped: str = ""
    ran: Mapping[str, frozenset[str]] = field(default_factory=dict)  #: each part, and what ran it
    died: str = ""  #: the error the world died of, in words: no pickle can lose or change one
    fault: Exception | None = None  #: that error itself, never carried between processes


def _apart(*ask: Any) -> Account:
    return replace(live_world(*ask), fault=None)


def _lives(cores: int, ends: list[Account], asks: Sequence[tuple[Any, ...]]) -> list[Account]:
    """The worlds lived, each one's account put on ends the moment it ends: here one by one up to
    a death, or in spawned processes, where a world that dies stops no other and hides none."""
    if cores == 1:
        for ask in asks:
            ends.append(live_world(*ask))
            if ends[-1].died:
                break
        return ends

    def ended_well(world: Future[Account]) -> None:
        if world.exception() is None:  #: else its process was killed
            ends.append(world.result())

    with ProcessPoolExecutor(cores, mp_context=get_context("spawn")) as pool:
        asked = [pool.submit(_apart, *ask) for ask in asks]
        for world in asked:
            world.add_done_callback(ended_well)
        return [world.result() for world in asked]


def live_world(
    folder: Path,
    archive: Archive,
    room: Settings,
    rates: Rates,
    seed: int,
    planted: str = "",
) -> Account:
    """One world lived from its seed alone, under folder (kept, emptied as the world starts),
    on a census of its own, and its account; if it dies, its account so far and what it died of."""
    book_fills._kind.cache_clear()  #: a world is lived cold: a part a warm cache spares is
    book_fills._side.cache_clear()  #: still a part the census sees, in a spawned process or not
    census = Census(PATH)  #: the making of a world is SimCity's own work, and no scenario's
    life, died, fault = None, "", None
    try:
        if folder.exists():
            rmtree(folder)  #: a leftover that cannot go fails loudly, naming its path
        folder.mkdir(parents=True)
        life = _Life(folder, archive, room, rates, seed, census, planted)
        try:
            _live(life)
        except ValueError as refusal:  #: the desk's own word that it cannot go on
            life.stopped = f"on day {len(life.records) + 1}, saying: {refusal}"
        census.now(RECKONING)
        _long_only(life)
    except Exception as error:
        logging.exception("SimCity's world %s died", seed)
        fault, died = error, f"{type(error).__name__}: {error}"
    finally:
        census.now(None)
    if life is None:
        return Account(seed, died=died, fault=fault)
    whole = min(len(life.records), len(life.caused))  #: the day a world dies in has no cause yet
    return Account(
        seed,
        tuple(life.records[:whole]),
        tuple(life.caused[:whole]),
        life.pretend.met,
        life.deaths,
        life.trips,
        life.kept,
        frozenset(life.done),
        () if died else tuple(sorted(life.owing)),  #: owed at a world's end, never at its death
        frozenset(life.held),
        frozenset() if died else frozenset(life.left),
        life.stopped,
        {part: frozenset(ran) for part, ran in census.ran.items()},
        died,
        fault,
    )


def _row(night: Night) -> tuple[object, ...]:
    said = ("; ".join(names) for names in (night.idle, night.bare, night.broken))
    money = (night.deaths, night.withheld, night.trips, night.profit, night.market)
    head = (night.at.isoformat(), "GREEN" if night.green else "RED", night.worlds, night.days)
    return (*head, *night.met.values(), *money, *said)


def _free(life: _Life, on: date) -> list[str]:
    """The lines no open record of a planted fault explains: only on one can a break be nobody's."""
    return [x.symbol for x in life.begun(on) if x.symbol not in {p.line for p in life.open}]


def _first_stops(life: _Life) -> None:
    """The first fit morning's stop is moved and a sale weighed against the gap limit, once."""
    life.census.now(STOPS)
    _stops(life)
    life.done.add(STOPS)
    life.census.now(DAY)


def _break(life: _Life, on: date, agreed: bool) -> bool:
    """The weekend's break of the book, on the first morning after a day the book agreed, with a
    line no fault explains: a stranger's share, no random fault in the world to hide it, no stop
    needed (so a world of twelve sessions breaks). True: the day is lived."""
    free = _free(life, on)
    if not (agreed and life.planted == NO_FAULT and NO_FAULT not in life.done and free):
        return False
    life.done.add(NO_FAULT)
    life.pretend.inject(free[0], 1)
    life.live(on)
    return True


def eventful(rng: random.Random, left: int, owed: int) -> bool:
    """A fit morning has a scenario: the one-in-EVENTFUL draw, always made; forced when no
    more sessions are left than scenarios owed."""
    return rng.randrange(EVENTFUL) == 0 or left <= owed


def _sessions(life: _Life) -> Iterable[tuple[int, date, random.Random]]:
    """The days the life lives, in order, each with how many sessions are left, itself counted."""
    days = sorted({b.day for bs in life.market.values() for b in bs if b.day > life.began})
    turn = copy(life.rng)  #: a stream of its own, for the order things wait their turn
    for left, on in zip(range(len(days), 0, -1), days, strict=True):
        life.rng.seed(f"{life.seed}/{on}")  #: the day's draws: the world and day alone
        turn.seed(f"{life.seed}/{on}/turn")
        yield left, on, turn


def _days(life: _Life) -> None:
    """The life, day by day; on one in EVENTFUL mornings, a thing is done."""
    census, pretend, todo = life.census, life.pretend, list[Event]()
    pretend.quiet = life.planted == NO_FAULT  #: no random fault from the first morning
    for left, on, turn in _sessions(life):
        census.now(DAY)
        morning(life, on)
        agreed = bool(life.records) and not life.records[-1].mismatches
        if (fit := agreed and pretend.stops()) and STOPS not in life.done:
            _first_stops(life)
        if _break(life, on, agreed):
            continue
        weekend = life.planted not in ("", NO_FAULT) and THROUGH not in life.done  #: no draw
        if fit and (weekend or eventful(life.rng, left, len(todo) or len(EVENTS))):
            todo = todo or turn.sample(EVENTS, len(EVENTS))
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
            life.live(on)  #: a day with no scenario


def _live(life: _Life) -> None:
    """The days lived, each buy judged as it meets the gate, and the life's reckoning."""
    with _watched(life) as met:
        _days(life)
    census, pretend = life.census, life.pretend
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
    _cost_and_limits(life, theirs, met)
    life.held = {orders.strategy_of(fill.order_id) for fill in fills if fill.quantity > 0}


def _cost_and_limits(life: _Life, theirs: Sequence[broker.Fill], met: Met) -> None:
    """The reckoning's promises of the conformance cost and of the limits on a buy."""
    cash, costs = book.dealt(life.desk, life.market, date.max, date.min, 0)
    kind = book.conformance_cost(life.desk, life.market)
    life.promise("the conformance cost is cash less costs", kind == cash - costs.total)
    life.promise("no buy fills on a day past a loss limit", not _past_loss(life, theirs))
    roomy, capped, unknown = _past_limits(life, met, theirs)
    life.promise("no holding costs more than its line's room", not roomy)
    life.promise("no buy takes the book past the open risk cap", not capped)
    life.promise("every buy judged has its size, stop and rate kept", not unknown)


@dataclass(frozen=True)
class _Stood:
    """A BUY AS IT MET THE GATE: what was held and what was at work at that moment."""

    order: orders.Order
    shares: int  #: held of its own line
    own: Mapping[str, Decimal | Unrated | None]  #: each held line's pounds at risk (_own_risk)
    handed: AtRisk  #: the same, as the gate was handed them
    working: tuple[orders.Order, ...]  #: the desk's buys past the gate and not yet filled


Met = dict[str, _Stood]  #: each buy judged, by its order id


@contextmanager
def _watched(life: _Life) -> Iterator[Met]:
    """A WATCHER ROUND THE SEND PATH'S GATE: each buy of the desk's own is judged as it comes, and
    the order then passed on. An order that comes again, after a restart, is judged again."""
    gate: Callable[..., str | None] = vars(book)["gate"]
    met, asks = Met(), signature(orders.gate)

    def judges(*given: Any, **named: Any) -> str | None:
        ask = asks.bind(*given, **named).arguments
        order = ask["order"]
        if isinstance(order, orders.Order) and _judged(order.order_id):
            met[order.order_id] = _stands(life, order, ask.get("at_risk"))
        return gate(*given, **named)

    with patch.object(book, "gate", judges):
        yield met


def _judged(name: str) -> bool:
    """Whether the order is a buy of the desk's own, held to both limits: not the drill's (its name
    holds no strategy), the holding's, a buy-back's or a stranger's."""
    apart = (orders.BALANCED_WORD, orders.BUYBACK, "stranger")
    ours = not name.startswith("drill-") and book.kind(name) == "desk"
    return ours and orders.strategy_of(name) not in apart


def _stands(life: _Life, order: orders.Order, counted: AtRisk | None) -> _Stood:
    """The shares, stops and rates of this moment, and the pounds the gate was handed. The send
    path books every fill the broker has before it asks the gate (book._cleared, by _compare), so
    a buy is in the ledger or at work whole: the broker cancels what a part fill leaves."""
    shares = book_fills.side(life.desk, book.positions(life.desk), order.order_id)
    buys = [x for x in life.pretend._working.values() if isinstance(x, orders.Order)]
    working = tuple(x for x in buys if _judged(x.order_id))
    held = shares.get(order.line.symbol, 0)
    return _Stood(order, held, _own_risk(life.desk, shares), counted or {}, working)


def _told_of(life: _Life, at: _Stood, got: Mapping[str, int]) -> tuple[bool, bool, bool]:
    """Whether the buy took its line past its room, and the book past the open risk cap, and
    whether a held line's pounds could not be counted. Each line counts at the more of the night's
    own sum and the gate's. got: the shares each buy got, so one at work counts as it filled."""
    order, shares, due = at.order, at.order.quantity + at.shares, dict[str, Decimal]()
    for x in at.working:
        n, symbol = got.get(x.order_id, 0), x.line.symbol
        shares += n * (symbol == order.line.symbol)
        due[symbol] = due.get(symbol, Decimal(0)) + _risked(x, n)
    whole = replace(order, quantity=shares)
    roomy = orders.cost(whole, life.room.fees) > orders_size.room(order.line, life.room)
    risk, unsure = _risked(order, order.quantity), False
    for symbol in {*at.own, *at.handed, *due}:
        own, handed = at.own.get(symbol), at.handed.get(symbol)
        unsure |= isinstance(own, Unrated) or isinstance(handed, Unrated)
        unsure |= symbol in at.own and own is None and handed is None
        mine = (own if isinstance(own, Decimal) else Decimal(0)) + due.get(symbol, Decimal(0))
        risk += max(mine, handed if isinstance(handed, Decimal) else Decimal(0))
    return roomy, risk > life.room.capital * life.room.open_risk, unsure


def _risked(order: orders.Order, shares: int) -> Decimal:
    """The pounds so many shares of the buy lose from its price down to its stop."""
    return shares * (order.price - order.stop) * order.fx


def _own_risk(root: Path, held: Mapping[str, int]) -> dict[str, Decimal | Unrated | None]:
    """The night's own sum for each held line, never below nothing: its shares from the price the
    desk itself last paid down to the stop kept under the line's latest buy, a stranger's too.
    Unrated: no stop or rate is kept. None: the desk bought none. The holding's is left out."""
    stops, risk = book_parts2.levels(root), dict[str, Decimal | Unrated | None]()
    bought = [f for f in book.fills(root) if f.quantity > 0 and book.kind(f.order_id) == "desk"]
    for symbol, shares in held.items():
        line = [f for f in bought if f.symbol == symbol]
        own = [n for n, f in enumerate(line) if orders.strategy_of(f.order_id) != "stranger"]
        if not own:
            risk[symbol] = None
            continue
        buy = line[own[-1]]
        if orders.strategy_of(buy.order_id) == orders.BALANCED_WORD:
            continue
        kept = [stops[i] for f in line[own[-1] :] if (i := f"{f.order_id}-stop") in stops]
        rate = stops.get(f"{buy.order_id}-fx")
        if not kept or rate is None:
            risk[symbol] = Unrated(f"{buy.order_id}: no stop or rate kept")
        else:
            risk[symbol] = max(shares * (buy.price - kept[-1]) * rate, Decimal(0))
    return risk


def _past_limits(
    life: _Life, met: Met, fills: Sequence[broker.Fill]
) -> tuple[list[str], list[str], list[str]]:
    """The desk's buys that filled and, as each met the gate (_watched), took a holding past its
    line's room, took the book past the open risk cap, or could not be judged: one that never met
    the gate is not judged."""
    got = Counter[str]()
    for fill in (f for f in fills if f.quantity > 0 and _judged(f.order_id)):
        got[fill.order_id] += fill.quantity
    unmet = (False, False, True)
    said = {n: _told_of(life, met[n], got) if n in met else unmet for n in got}
    roomy, capped, unknown = ([name for name, at in said.items() if at[n]] for n in range(3))
    return roomy, capped, unknown


def _past_loss(life: _Life, fills: Sequence[broker.Fill]) -> list[date]:
    """The days a desk buy, sent that day, filled past a loss limit, by the desk's side of the
    records before it, judged apart from the gate that refuses the buy."""
    past = list[date]()
    for fill in fills:
        on, sent = fill.day, fill.order_id.startswith(f"{fill.day:%Y%m%d}-")
        if fill.quantity <= 0 or not sent or book.kind(fill.order_id) != "desk":
            continue
        week = on.isocalendar()[:2]
        this = [r for r in life.records if r.day < on and r.day.isocalendar()[:2] == week]
        lost = {r.day: -day_parts._part(r, False, {}) for r in this}
        last = lost.get(day_parts._guarded_session(on, this), Decimal(0))
        room = life.room
        day_limit, week_limit = room.capital * room.day_loss, room.capital * room.week_loss
        if last >= day_limit or sum(lost.values()) >= week_limit:
            past.append(on)
    return past


def _long_only(life: _Life) -> None:
    """The desk is long only: no line is ever held short at the pretend broker, each named."""
    life.promise("the broker never holds a line short", not life.pretend.shorted())
    for symbol in life.pretend.shorted():
        life.promise(f"the broker held {symbol} short", False)


def _shut(
    root: Path, lines: Iterable[Line], trips: Iterable[book.RoundTrip], fills: Sequence[broker.Fill]
) -> bool:
    """The trips close every share the fills sold, but for at most the shares, on either leg, of a
    fill owed its rate (book._rate_owed: no trip until the rate is kept, never a guess)."""
    owed = set(book._rate_owed(root, lines))
    left = sum(-f.quantity for f in fills if f.quantity < 0) - sum(-t.sell.quantity for t in trips)
    return 0 <= left <= sum(abs(f.quantity) for f in fills if f.execution_id in owed)


def night(at: datetime, lives: Sequence[Account], archive: Archive) -> Night:
    """What the worlds' accounts came to, beside no night before."""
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
    broken, rows = _broken(lives)
    asked = {(decision.strategy, decision.action) for decision in alone}
    if not {(r, to) for r in strategy.STRATEGIES for to in (Action.BUY, Action.SELL)} <= asked:
        broken.append("every rule asks to buy and to sell somewhere in the saved data")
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


def _broken(lives: Sequence[Account]) -> tuple[list[str], dict[str, Finding]]:
    """The promises the worlds lived broke, each named once with its worlds, and their rows."""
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
    rows = _rows(lives, broke)
    broken += [
        f"world {life.seed} day {r.day.isoformat()} book not the broker's with no fault planted "
        f"that day, lines {', '.join(r.mismatches)}"
        for life in lives
        for r, cause in zip(life.records, life.caused, strict=True)
        if r.profit is None and cause in ("", DAY)
    ]
    if apart := rows.get(NO_FAULT):
        broken.append(f"{NO_FAULT} ({apart.count} days, first world {apart.first})")
    return broken, rows


def breaks(
    root: Path, lives: Sequence[Account], worlds: Sequence[int], archive: Archive
) -> list[str]:
    """What the finished worlds of a night that died had broken, or raised beside those kept."""
    broken, rows = _broken(sorted(lives, key=lambda life: life.seed))
    dead = [x for x in lives if x.died and x.died.partition(":")[0] not in BENIGN]
    broken += [f"world {x.seed} died of {x.died}" for x in dead]
    return [
        *broken,
        *alarms(rows, len(worlds), past(root), mark(worlds, [x.symbol for x in archive]), DEALT),
    ]


def _rows(lives: Sequence[Account], broke: Mapping[str, Sequence[int]]) -> dict[str, Finding]:
    """EVERY FINDING OF THE NIGHT AS A ROW, with its count and first world: promises broken (in
    worlds), days the book was not the broker's by cause, days left unlived, lines left out."""
    seen = {f"promise: {words}": (len(w), w[0], dict(Counter(w))) for words, w in broke.items()}
    for life in lives:
        found = [f"unlived: {s}" for s in life.owing] + [f"left out: {s}" for s in life.left]
        found += ["the desk stops on no day"] * bool(life.stopped)
        for record, cause in zip(life.records, life.caused, strict=True):
            if record.profit is None:  #: each apart day is explained by its own planted fault
                found.append(NO_FAULT if cause in ("", DAY) else f"book not the broker's, {cause}")
        for key in found:
            count, first, by = seen.get(key, (0, life.seed, {}))
            seen[key] = (count + 1, first, {**by, life.seed: by.get(life.seed, 0) + 1})
    return {key: Finding(*row) for key, row in seen.items()}


if __name__ == "__main__":
    from desk import simcitycmd

    raise SystemExit(simcitycmd.main())
