"""simcity_night - SimCity's night and its worlds: the night's one record, with the words that
tell it, and a world's market dealt again from the saved lines; and its mishaps done to a desk's
morning (shares behind its back, every line opening at its low, the kill switch pulled), folded
in from simcity_parts2. desk.simcity gives them out."""

from __future__ import annotations

import json
import random
import re
from collections.abc import Callable, Mapping, Sequence
from contextlib import redirect_stdout, suppress
from dataclasses import asdict, dataclass, replace
from datetime import UTC, date, datetime, time
from decimal import Decimal
from io import StringIO
from itertools import chain, pairwise
from pathlib import Path
from typing import TYPE_CHECKING

from desk import book, kill, orders, venues
from desk.broker import Fault, Pretend, Report
from desk.day_parts import Clause
from desk.halt import Stopped
from desk.lines import Line
from desk.orders import Order, Sale, Settings, pennies
from desk.store import Bar

if TYPE_CHECKING:
    from desk.simcity import _Life

Archive = Mapping[Line, Sequence[Bar]]
MONTH = 20  #: sessions of a line's that stay together, in their saved order, in every world


FINDINGS = "simcity_findings.json"  #: each night's rows, kept beside simcity.csv
LOST = "night {} ended with no verdict"  #: what the next night says of one that died
NIGHTS_KEPT = 30  #: nights of rows kept
#: a deep night on the deep record: its time, how many worlds it lived, and which
TOLD = (
    r"^(?:RED(?: \(SIMULATION\))?: )?SIMCITY (?:GREEN|RED), (\S+ \d\d:\d\d) UTC\. "
    r".*?lived (\d+) seeded .*?Full: seeds (\d+-\d+) of "
)


@dataclass(frozen=True)
class Finding:
    """ONE ROW OF THE NIGHT: how many worlds or days it was seen on, and the first world."""

    count: int
    first: int | None


@dataclass(frozen=True)
class Past:
    """A night's rows as kept: its verdict is None until the night has ended with one."""

    at: str
    worlds: int
    verdict: str | None
    rows: Mapping[str, int]
    seeds: str | None = None  #: its worlds by number (numbered); None: kept before they were said
    #: the rows that were new or doubled on a red night of its worlds, still seen; None: not said
    unexplained: tuple[str, ...] | None = None


def numbered(worlds: Sequence[int]) -> str:
    """The worlds by number: 40-79 for a run of them, else each."""
    if list(worlds) == list(range(worlds[0], worlds[0] + len(worlds))) and len(worlds) > 1:
        return f"{worlds[0]}-{worlds[-1]}"
    return ",".join(map(str, worlds))


def past(root: Path) -> list[Past]:
    """The nights kept under root, oldest first; none before the first night."""
    path = root / FINDINGS
    if not path.exists():
        return []
    kept = json.loads(path.read_text("utf-8"))  # bounded: the last NIGHTS_KEPT nights only
    nights = [Past(**night) for night in kept]
    return [
        n if n.unexplained is None else replace(n, unexplained=tuple(n.unexplained)) for n in nights
    ]


def keep(root: Path, nights: Sequence[Past]) -> None:
    """The last NIGHTS_KEPT nights, written whole."""
    root.mkdir(parents=True, exist_ok=True)
    text = json.dumps([asdict(n) for n in nights[-NIGHTS_KEPT:]], indent=1)
    (root / FINDINGS).write_text(text, encoding="utf-8")


def seeded(root: Path, record: Path) -> None:
    """Each kept night that does not say its worlds learns them from its own line on the deep
    record, which names them; a night with no such line stays as it is, never guessed."""
    if not record.exists() or not (nights := past(root)):
        return
    found = re.findall(TOLD, record.read_text("utf-8"), re.MULTILINE)
    told = {(at, int(count)): seeds for at, count, seeds in found}
    known = [
        replace(n, seeds=n.seeds or told.get((n.at[:16].replace("T", " "), n.worlds)))
        for n in nights
    ]
    if known != nights:
        keep(root, known)


def alarms(
    rows: Mapping[str, Finding], worlds: int, nights: Sequence[Past], seeds: str | None = None
) -> tuple[str, ...]:
    """What turns the night red beside the nights before: a night left with no verdict, a row
    that is new or has doubled since the last night of the SAME worlds by number (seeds), or,
    where none has a verdict, of as many worlds. None on a first night of its size."""
    said = [LOST.format(n.at) for n in nights[-1:] if n.verdict is None]
    beside = _beside(worlds, nights, seeds)
    for key, f in rows.items() if beside else ():
        last, world = beside.rows.get(key, 0) if beside else 0, f"first world {f.first}"
        if last == 0:
            said.append(f"NEW: {key} ({f.count}, {world})")
        elif f.count >= 2 * last:
            said.append(f"DOUBLED: {key} (was {last}, now {f.count}, {world})")
    return tuple(said)


def _beside(worlds: int, nights: Sequence[Past], seeds: str | None) -> Past | None:
    """The night a night is set beside (alarms); None before the first of its size."""
    size = [n for n in nights if n.worlds == worlds and n.verdict is not None]
    same = [n for n in size if seeds is not None and n.seeds == seeds] or size
    return same[-1] if same else None


def standing(rows: Mapping[str, Finding], beside: Past | None) -> tuple[str, ...]:
    """THE ROWS A RED NIGHT LEFT UNEXPLAINED that are seen again: no rise since, so no alarm, and
    never passed in silence. A red night that kept no such list leaves every row of its own but
    the lines left out by design."""
    if beside is None:
        return ()
    left = beside.unexplained
    if left is None:
        red = beside.verdict == "RED"
        left = tuple(k for k in beside.rows if red and not k.startswith("left out: "))
    return tuple(k for k in rows if k in left)


def begun(root: Path, at: datetime, worlds: Sequence[int]) -> list[Past]:
    """The nights before, kept with this one begun and no verdict yet; a night that dies leaves
    it so, and the next is red for it."""
    nights = past(root)
    keep(root, [*nights, Past(at.isoformat(), len(worlds), None, {}, numbered(worlds))])
    return nights


def ended(
    root: Path, at: datetime, nights: Sequence[Past], night: Night, worlds: Sequence[int]
) -> Night:
    """The night with what is red in it beside the nights before, kept with its verdict."""
    seeds = numbered(worlds)
    night = replace(night, alarms=alarms(night.rows, night.worlds, nights, seeds))
    beside = _beside(night.worlds, nights, seeds)
    again = standing(night.rows, beside)
    had = beside.rows if beside else {k: f.count for k, f in night.rows.items()}
    risen = tuple(
        k for k, f in night.rows.items() if k not in again and f.count >= 2 * had.get(k, 0)
    )
    night = replace(night, again=again, beside=beside.at if beside else "")
    verdict = "GREEN" if night.green else "RED"
    keep(
        root,
        [
            *nights,
            Past(at.isoformat(), night.worlds, verdict, night.counts(), seeds, again + risen),
        ],
    )
    return night


@dataclass(frozen=True)
class Night:
    """ONE NIGHT'S RECORD: what the desk's lives came to over the worlds, the census, and every
    promise of the desk's the night saw broken. Green is no part bare and no promise broken."""

    at: datetime
    worlds: int  #: seeded worlds lived, each from holding nothing to its end or the desk's stop
    days: int  #: sessions lived in them all, each with its own day's record
    met: Mapping[Fault | None, int]  #: the orders at the broker's door, by the fault each met
    deaths: int  #: times the desk died mid-send and was started again
    withheld: int  #: days whose profit was withheld, the book not the broker's
    trips: int  #: round trips closed, in the worlds lived to their end
    profit: Decimal  #: pounds after every cost: the days' records added up
    market: Decimal  #: pounds the capital would have made simply holding the market
    idle: tuple[str, ...]  #: the rules that held no line in any world lived to its end
    census: Mapping[str, tuple[str, ...]]  #: each part of the money path, and what ran it
    broken: tuple[str, ...]
    left: tuple[str, ...]  #: lines left out of a world on days before their first bar
    #: each world's days, in order: the clauses of a clean FIRST-LIGHT day each one held
    weeks: Mapping[int, tuple[frozenset[Clause], ...]]
    rows: Mapping[str, Finding]  #: every finding of the night, its count and first world
    alarms: tuple[str, ...] = ()  #: the rows new or doubled since last night, and a missing verdict
    again: tuple[str, ...] = ()  #: the rows an earlier red night left unexplained, seen again
    beside: str = ""  #: when the night it is set beside began

    @property
    def bare(self) -> tuple[str, ...]:
        """The parts no scenario ran."""
        return tuple(part for part, ran in self.census.items() if not ran)

    @property
    def green(self) -> bool:
        return not (self.bare or self.broken or self.alarms)

    def counts(self) -> dict[str, int]:
        """The night's rows as kept for the next: each one's count."""
        return {key: f.count for key, f in self.rows.items()}

    def lapsed(self) -> Mapping[Clause, int]:
        """The days, over all worlds, on which each clause of a clean day did not hold."""
        days = [day for week in self.weeks.values() for day in week]
        return {c: sum(c not in held for held in days) for c in Clause}

    def words(self) -> str:
        """One message, in plain English, for whoever must be told."""
        met = "; ".join(f"{fault.value}: {n}" for fault, n in self.met.items() if fault)
        idle = f" Rules that never held a line: {', '.join(self.idle)}." if self.idle else ""
        bare = f" NO SCENARIO for {', '.join(self.bare)}." if self.bare else ""
        broken = f" BROKEN: {'; '.join(self.broken)}." if self.broken else ""
        lapsed = "; ".join(f"{c.name} {n}" for c, n in self.lapsed().items() if n)
        clauses = f" Days a clause of a clean day failed: {lapsed}." if lapsed else ""
        left = f" Left out until their first bar: {', '.join(self.left)}." if self.left else ""
        worse = f" RED BY NAME: {'; '.join(self.alarms)}." if self.alarms else ""
        again = "; ".join(f"{k} ({self.rows[k].count})" for k in self.again)
        if again:
            worse += (
                f" STILL UNEXPLAINED: a red night left these rows and they are seen again; a night "
                f"is red only for a row new or doubled since the one it is set beside "
                f"({self.beside[:16]}), so a green here does not clear them: {again}."
            )
        return (
            f"SIMCITY {'GREEN' if self.green else 'RED'}, {self.at:%Y-%m-%d %H:%M} UTC. The desk "
            f"lived {self.worlds} seeded worlds, {self.days} days, at the pretend broker. Of its "
            f"orders {self.met[None]} met no fault; {met}. It died mid-send and was started again "
            f"{self.deaths} times. On {self.withheld} days the book was not the broker's and the "
            f"profit withheld. {self.trips} round trips made {self.profit} pounds after every "
            f"cost; holding the market made {self.market}.{idle} Census: {len(self.census)} "
            f"parts of the money path, {len(self.bare)} with no scenario.{bare}{broken}{left}"
            f"{clauses}{worse}"
        )


def _market(archive: Archive, rng: random.Random) -> dict[Line, tuple[Bar, ...]]:
    """A WORLD'S MARKET: every saved line on its own days from its own first bar, each bar's shape
    kept against the close before it, to the penny; the days dealt again a MONTH at a time."""
    market = {}
    for line, bars in sorted(archive.items(), key=lambda item: item[0].symbol):
        steps = list(pairwise(bars))
        months = [steps[at : at + MONTH] for at in range(0, len(steps), MONTH)]
        rng.shuffle(months)
        made = list(bars[:1])
        level = made[0].close if made else Decimal(0)  #: the world's close, before rounding
        for kept, (before, bar) in zip(bars[1:], chain.from_iterable(months), strict=True):
            shape = (bar.open, bar.high, bar.low, bar.close)
            start, high, low, close = (pennies(p * level / before.close) for p in shape)
            made.append(Bar(kept.day, start, high, low, close, bar.volume))
            level *= bar.close / before.close
        market[line] = _restored(line, made)
    return market


def _restored(line: Line, bars: Sequence[Bar]) -> tuple[Bar, ...]:
    """The line with each session the store withdrew (#2088, VUAG 2019-05-23) lived as a still
    day at the close before it: the world goes on; HOLE and PARKED prove the day's refusal."""
    have = {bar.day: bar for bar in bars}
    for d in venues.sessions(line.venue, bars[0].day, bars[-1].day) if bars else ():
        if d not in have and d not in line.suspended:
            have[d] = Bar(d, *(have[max(k for k in have if k < d)].close,) * 4, 0)
    return tuple(have[d] for d in sorted(have))


def _behind(life: _Life, on: date) -> None:
    """Shares the desk did not buy are at the broker before the day: the seed's number of them,
    on any line the world has begun, the desk's own among them: a sale of them leaves the desk's
    stop on its own shares, as IBKR does (R-MONEY-50). The desk sells them, or names them."""
    symbol = life.rng.choice(life.begun(on)).symbol
    life.pretend.inject(symbol, life.rng.randint(1, 50))
    record = life.live(on)
    mine = [
        f.quantity for f in book.fills(life.desk) if f.order_id == f"{on:%Y%m%d}-stranger-{symbol}"
    ]
    sold = (bool(mine) and sum(mine) == 0) or symbol in record.mismatches
    life.promise("a position the desk did not make is sold or named", sold)


def _gapped(life: _Life, on: date) -> bool:
    """Every line opens at the day's low; the stop under each buy it fills is then moved under
    that fill, never left where the close put it. False when no buy filled: still owed."""
    life.market = {
        x: tuple(replace(b, open=b.low) if b.day == on else b for b in bars)
        for x, bars in life.market.items()
    }
    life.pretend.reopen(on, life.market)
    life.live(on)
    lines = {x.symbol: x for x in life.market}
    paid = {f.symbol: f.price for f in book.fills(life.desk) if f.quantity > 0 and f.day == on}
    due = {s: orders.stop_under(lines[s], p) for s, p in paid.items()}
    rests = {s: level for s, (_, level) in life.pretend.resting_stops().items()}
    fits = all(rests[s] == due[s] for s in rests & due.keys())
    life.promise("a stop rests where its fill puts it", fits)
    shares = book.positions(life.desk)  #: what is held, bought on the gap day or before it
    held = {f.symbol: f for f in book.fills(life.desk) if f.quantity > 0 and f.symbol in shares}
    lows = {x.symbol: b.low for x, bars in life.market.items() for b in bars if b.day == on}
    gone = [
        s
        for s, f in held.items()
        if s in lows
        and _past_the_limit(
            lines[s],
            f.price,
            min(f.quantity, shares[s]),
            lows[s],
            life.rates[lines[s].currency],
            life.room,
        )
    ]
    life.promise("a gap down to the low leaves a stop's loss inside the gap limit", not gone)
    return bool(held)


def _past_the_limit(
    line: Line, bought: Decimal, shares: int, low: Decimal, fx: Decimal, room: orders.Settings
) -> bool:
    """Whether shares bought at `bought`, their stop under it, lose past the gap limit when the
    day opens at `low`: the sale is at the stop, or at the low where that jumps it (STP-10)."""
    order = orders.Order("gap", line, shares, bought, fx, orders.stop_under(line, bought))
    return orders.gapped(order, min(low, order.stop), room)


def _killed(life: _Life, on: date) -> None:
    """The switch is pulled before the day and released after its record; then the drill."""
    at, reached = datetime.combine(on, time(7), UTC), life.pretend.submitted()
    said = kill.pull(life.desk, life.pretend, at, "SimCity pulls it for a day")
    life.live(on)
    quiet = life.pretend.submitted() == reached and "KILL SWITCH ON" in said.words()
    life.promise("with the kill switch on nothing reaches the broker, and the desk says so", quiet)
    with redirect_stdout(StringIO()) as told:  #: released as he does: his typed command
        typed = kill.main([str(life.desk), "release", "SimCity releases it"], lambda: at)
    off = typed == 0 and "SimCity releases it" in told.getvalue() and not book.killed(life.desk)
    life.promise("his typed release turns the switch off and says so in his words", off)
    with suppress(kill.Failed):  #: a drill that failed is not on the record: said below
        kill.drill(life.desk, at)
    life.promise("the kill switch's drill is on the record", kill.drilled(life.desk, on))


class _Mute(Pretend):
    """The one pretend account whose place meets silence for the order ids in `mute`, unheard."""

    def __init__(self, archive: Archive, mute: frozenset[str]) -> None:
        super().__init__(archive, {}, set())
        self._mute = mute
        self.silenced = False  #: a place met its silence

    def place(self, order: Order | Sale) -> Report:
        """The broker's answer to a drawn order never ends; any other is the pretend's."""
        if order.order_id in self._mute:  #: the broker has it, fills it, and falls silent
            super().place(order)
            self.silenced = True
            raise TimeoutError(f"{order.order_id}: the broker gave no end to its answer")
        return super().place(order)


def back_to_back(
    root: Path,
    day: date,
    archive: Archive,
    silent: int,
    after: Callable[[int, Pretend], None] = lambda *_: None,
) -> list[str]:
    """Five conformance runs one after another on one pretend account, each a buy of the archive's
    first line then its sale, the place of run `silent` drawn silent. After each run (and `after`,
    the world's own hand on the account) the account holds nothing the run left and the switch is
    off, or on naming the order that pulled it; a switch so named is released, with the fault in
    the reason, before the next run. The promises broken, none when all were kept."""
    line = next(iter(archive))
    broker = _Mute(archive, frozenset({f"c{silent}"}))
    broker.open(day)
    broke = list[str]()
    for run in range(1, 7):  #: the sixth is only the last run's end
        left = [*broker.working(), *(s for s, _ in broker.holdings()), *dict(broker.stops())]
        why = book.killed(root)
        if left or (why and f"c{silent}:" not in why):
            broke.append(f"run {run} would begin on {left or why}")
        if run == 6:
            break
        if why and f"c{silent}:" in why:
            at = datetime.combine(day, time(9), UTC)
            kill.release(root, at, f"c{silent}: the broker's answer never ended; examined")
        buy = Order(f"c{run}", line, 10, Decimal(50), Decimal(1), Decimal(45))
        with suppress(book.Alarm, Stopped):
            book.send(root, broker, buy, Settings(Decimal(10_000)))
        for _, shares in broker.holdings():
            sale = Sale(f"s{run}", line, shares)
            with suppress(Stopped):  #: a book that finds the account unlike its own sells nothing
                book.send(root, broker, sale, Settings(Decimal(10_000)))
        if book.fills(root) != broker.fills() or broker.submitted().count(f"c{run}") > 1:
            broke.append(f"run {run}'s answer was never heard: the book is not the broker's")
        after(run, broker)
    if not broker.silenced:
        broke.append(f"the silence drawn into run {silent} was not played")
    return broke
