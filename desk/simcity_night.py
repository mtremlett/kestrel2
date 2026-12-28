"""simcity_night - SimCity's night and its worlds: the night's one record, with the words that
tell it, and a world's market dealt again from the saved lines; and its mishaps done to a desk's
morning (shares behind its back, every line opening at its low, the kill switch pulled), folded
in from simcity_parts2. desk.simcity gives them out."""

from __future__ import annotations

import json
import random
import re
from collections.abc import Iterable, Iterator, Mapping, Sequence
from contextlib import redirect_stdout, suppress
from dataclasses import asdict, dataclass, field, replace
from datetime import UTC, date, datetime, time
from decimal import Decimal
from hashlib import sha256
from io import StringIO
from itertools import chain, pairwise
from pathlib import Path
from typing import TYPE_CHECKING, Any

from desk import book, kill, orders, streak, venues
from desk.broker import Fault
from desk.day_parts import Clause
from desk.lines import Line
from desk.orders import pennies
from desk.store import Bar

if TYPE_CHECKING:
    from desk.simcity import _Life

Archive = Mapping[Line, Sequence[Bar]]
MONTH = 20  #: sessions of a line's that stay together, in their saved order, in every world
WORLDS_TO = date(2026, 12, 24)  #: worlds are dealt from bars to this day; a commit moves it

FINDINGS = "simcity_findings.json"  #: each night's rows, kept beside simcity.csv
RISEN = re.compile(r"^((?:NEW|DOUBLED): (.*) \((?:was (\d+), now )?)\d+(, (first )?world (\w+)\))$")
WORLD_RISE = 3  #: days a row must rise by in one world alone to count: under it, chance (O731)
LINES_AFTER = " #"  #: parts a night's seeds from the hash of its tradable lines
APPROVED = "f1611aa8e plus 77484cb1f"  #: the one desk code he approved on 26 Dec for a baseline
NIGHTS_KEPT = 30  #: nights of rows kept
BASELINE = "simcity_baseline.json"  #: seeds lived on an earlier commit, for a night with none


@dataclass(frozen=True)
class Finding:
    """ONE ROW OF THE NIGHT: how many worlds or days it was seen on, and the first world."""

    count: int
    first: int | None
    by_world: Mapping[int, int] = field(default_factory=dict, compare=False)  #: count per world


@dataclass(frozen=True)
class Past:
    """A night's rows as kept: its verdict is None until the night has ended with one."""

    at: str
    worlds: int
    verdict: str | None
    rows: Mapping[str, int]
    seeds: str = ""  #: its worlds by number; "" on a night kept before they were said
    unexplained: Sequence[str] | None = None  #: rows a red night left, still seen; None: not said
    by_world: Mapping[str, Mapping[int, int]] | None = None  #: each row's count per world
    risen: Sequence[str] | None = None  #: its alarms, which stand till cleared; None: not kept
    dealt: str = ""  #: how its worlds' faults were dealt (RB-765): "" before it was kept
    bars: str = ""  #: the `fingerprint` of the bars its worlds were dealt from: "" not kept

    def ran(self, world: int) -> bool:
        """Whether this night lived that world, by the range its seeds name."""
        found = re.fullmatch(r"range\((\d+), (\d+)\)", self.seeds.partition(LINES_AFTER)[0])
        return found is not None and int(found[1]) <= world < int(found[2])


def past(root: Path) -> list[Past]:
    """The nights kept under root, oldest first; none before the first night."""

    path = root / FINDINGS
    text = path.read_text("utf-8") if path.exists() else "[]"  # bounded: NIGHTS_KEPT nights
    return [Past(**night) for night in json.loads(text, object_hook=_numbered)]


def _numbered(row: dict[str, Any]) -> dict[Any, Any]:
    """A kept row: json keys are text, so its worlds come back by number."""
    return {int(k): v for k, v in row.items()} if all(map(str.isdigit, row)) else row


def _prints(bars: Mapping[str, Sequence[Bar]]) -> dict[str, str]:
    """Each line's dealt bars' fingerprint: one price, day or volume moved and it is another."""
    return {line: sha256(repr(_dealt(held)).encode()).hexdigest() for line, held in bars.items()}


def fingerprint(bars: Mapping[str, Sequence[Bar]]) -> str:
    """One fingerprint of every line's dealt bars: a night on another is other worlds (RB-957)."""
    return sha256(json.dumps(_prints(bars), sort_keys=True).encode()).hexdigest()


def _dealt(bars: Sequence[Bar]) -> tuple[Bar, ...]:
    """The bars a world is dealt from: none after WORLDS_TO, so a later day deals no world again."""
    return tuple(bar for bar in bars if bar.day <= WORLDS_TO)


def keep_baseline(
    root: Path, night: Past, commit: str, later: Sequence[str], bars: Mapping[str, Sequence[Bar]]
) -> None:
    """The baseline (RB-899): a night's seeds lived on the desk's code of commit, with the files
    taken from a later day, and a fingerprint of the bars of every line its worlds were dealt."""
    root.mkdir(parents=True, exist_ok=True)
    kept = {"night": asdict(night), "commit": commit, "later": list(later), "bars": _prints(bars)}
    (root / BASELINE).write_text(json.dumps(kept, indent=1), encoding="utf-8")


def with_baseline(
    root: Path, nights: Sequence[Past], seeds: str, dealt: str, bars: Mapping[str, Sequence[Bar]]
) -> tuple[list[Past], tuple[str, ...]]:
    """The nights a night is judged beside, the baseline first among them only where its seeds
    have no night of their own on tonight's bars and it was lived on the same seeds, dealing and
    bars, in place of their nights on other bars (RB-957); and what was said of it: the lines whose
    bars moved, if any did, and it is set aside (RB-899), or the nights it left out."""
    path, here = root / BASELINE, fingerprint(bars)
    mine = [n for n in nights if n.verdict is not None and (n.dealt, n.seeds) == (dealt, seeds)]
    if not path.exists() or any(n.bars == here for n in mine):
        return list(nights), ()
    text = path.read_text("utf-8")  # bounded: one night, its lines' fingerprints
    kept = json.loads(text, object_hook=_numbered)
    base, commit, now = Past(**kept["night"]), kept["commit"], _prints(bars)
    if (base.seeds, base.dealt) != (seeds, dealt):
        return list(nights), ()
    if commit != APPROVED:
        return list(nights), (f"baseline of {commit} set aside, not the approved {APPROVED}",)
    if moved := sorted(k for k in now.keys() | kept["bars"] if now.get(k) != kept["bars"].get(k)):
        return list(nights), (f"baseline of {commit} set aside, bars moved: {', '.join(moved)}",)
    later, rest = ", ".join(kept["later"]) or "none", [n for n in nights if n not in mine]
    gone = f"; left out, on other bars: {', '.join(n.at for n in mine)}" if mine else ""
    return [base, *rest], (f"set beside the baseline of {commit}, files from later: {later}{gone}",)


def keep(root: Path, nights: Sequence[Past]) -> None:
    """The last NIGHTS_KEPT nights, written whole."""
    root.mkdir(parents=True, exist_ok=True)
    text = json.dumps([asdict(n) for n in nights[-NIGHTS_KEPT:]], indent=1)
    (root / FINDINGS).write_text(text, encoding="utf-8")


def mark(worlds: Sequence[int], lines: Iterable[str]) -> str:
    """How a night's worlds were dealt: its seeds and the set of lines it may trade, whatever their
    order; one line more or fewer re-deals every world, so is a new mark (root-blocker row 769)."""
    kinds = ",".join(sorted(set(lines)))
    tag = sha256(kinds.encode()).hexdigest()[:8]
    return f"{worlds}{LINES_AFTER}{tag}" if kinds else str(worlds)


def _lines(seeds: str) -> str:
    """The lines part of a mark: "" on a night kept before marks, never beside a marked one."""
    return seeds.partition(LINES_AFTER)[2]


def beside(worlds: int, nights: Sequence[Past], seeds: str) -> list[Past]:
    """The nights a night is set beside, the last of them: of the SAME worlds by number, or, where
    none of those has a verdict, of as many, so no red turns green for want of a night."""
    size = [n for n in nights if n.worlds == worlds and n.verdict is not None]
    size = [n for n in size if _lines(n.seeds) == _lines(seeds)]
    return [n for n in size if seeds and n.seeds == seeds] or size


def alarms(
    rows: Mapping[str, Finding],
    worlds: int,
    nights: Sequence[Past],
    seeds: str = "",
    dealt: str = "",
) -> tuple[str, ...]:
    """What turns the night red beside the nights before (O731, his 23 Dec): a row that is new, or
    has doubled over the whole night since the last beside it, or in one world alone doubled by
    `WORLD_RISE` days. None on a first night; a night that died is told, never red (his 22 Dec).
    Only nights whose faults were `dealt` the same way are set beside it (RB-765)."""
    said: list[tuple[str, int, int, str]] = []
    nights = [n for n in nights if n.dealt == dealt]
    same = beside(worlds, nights, seeds)
    for key, f in rows.items() if same else ():
        own = {w: kept.get(key, 0) for w, kept in _own_nights(f, nights).items()}
        alone = same[-1].seeds != seeds and len(own) == len(f.by_world) > 0
        last = sum(own.values()) if alone else same[-1].rows.get(key, 0)
        if f.count >= 2 * last:
            said.append((key, last, f.count, f"first world {f.first}"))
        for w, now in f.by_world.items():
            if w in own and now >= max(2 * own[w], own[w] + WORLD_RISE):
                said.append((key, own[w], now, f"world {w}"))
    return tuple(
        f"DOUBLED: {key} (was {was}, now {now}, {where})" if was else f"NEW: {key} ({now}, {where})"
        for key, was, now, where in said
    )


def _own_nights(f: Finding, nights: Sequence[Past]) -> dict[int, Mapping[str, int]]:
    """For each world of a row, the rows of the last night with a verdict that ran that world."""
    return {  #: a later night's rows take the place of an earlier one's
        world: {k: v.get(world, 0) for k, v in n.by_world.items()}
        for n in nights
        if n.verdict is not None and n.by_world is not None
        for world in filter(n.ran, f.by_world)
    }


def standing(night: Night, last: Past, before: Sequence[Past]) -> Iterator[str]:
    """The alarms the last night kept that stand till a row is as before it rose (RB-666)."""
    from desk.simcity import NO_FAULT  # noqa: PLC0415 - simcity gives this module out: a load cycle

    then = {k: Finding(n, None, (last.by_world or {}).get(k, {})) for k, n in last.rows.items()}
    own = [n for n in before if n.seeds == last.seeds] if last.seeds else before  #: RB-755 (B)
    kept = alarms(then, last.worlds, own, last.seeds) if last.risen is None else last.risen
    span = last.seeds.partition(LINES_AFTER)[0]  #: its range, whatever lines it marks (RB-898)
    ran = [n for n in before if n.seeds.partition(LINES_AFTER)[0] == span] if span else before
    dealt = {n.dealt for n in ran if n.verdict is not None}  #: what it was set beside (RB-865)
    kept = () if dealt and last.dealt not in dealt and NO_FAULT not in night.rows else kept
    for head, key, was, tail, whole, world in (RISEN.findall(said)[0] for said in kept):  #: or dies
        f = night.rows.get(key, Finding(0, None))
        now = f.count if whole else f.by_world.get(int(world), 0)
        if now >= max(1, 2 * int(was or 0)) and (whole or now - int(was or 0) >= WORLD_RISE):
            yield f"{head}{now}{tail}"


def begun(root: Path, at: datetime, worlds: Sequence[int], lines: Iterable[str] = ()) -> list[Past]:
    """The nights before, kept with this one begun and no verdict yet; a night that dies leaves
    it so, and the next names it in its words."""
    nights = past(root)
    keep(root, [*nights, Past(at.isoformat(), len(worlds), None, {}, mark(worlds, lines))])
    return nights


def ended(
    root: Path,
    at: datetime,
    nights: Sequence[Past],
    night: Night,
    seeds: str,
    dealt: str = "",
    bars: Mapping[str, Sequence[Bar]] | None = None,  #: the lines its worlds were dealt, by symbol
) -> Night:
    """The night, red for what rose tonight (worlds with no night of their own are set beside
    their baseline lived on the same bars, else the last good one too) or still stands; any other
    row a red night left is said until gone, whatever the baseline."""
    base, words = with_baseline(root, nights, seeds, dealt, bars or {})
    print_ = fingerprint(bars or {})
    last = beside(night.worlds, nights, seeds)
    own = any(n.seeds == seeds for n in beside(night.worlds, base, seeds))  #: RB-1094: baseline
    kept = [n for n in nights if n.risen is not None or n.verdict == "RED"]  #: no old green repeat
    reds = [n for n in kept if n.seeds == seeds or not own][-1:]
    said = [a for n in reds for a in standing(night, n, nights[: nights.index(n)])]
    good = base if own or len(base) > len(nights) else [n for n in base if n.verdict == "GREEN"]
    for before in (base, good):
        said += alarms(night.rows, night.worlds, before, seeds, dealt)
    rose = tuple(dict.fromkeys(said))
    risen = [k for k in night.rows if any(f": {k} (" in said for said in rose)]
    left = last[-1].unexplained if last else ()
    if left is None:  #: kept before it said: all its rows if red, but the lines left out by design
        left = [k for k in last[-1].rows if last[-1].verdict == "RED" and "left out: " not in k]
    again = tuple(k for k in night.rows if k in left and k not in risen)
    died = tuple(f"night {n.at} ended with no verdict" for n in nights[-1:] if n.verdict is None)
    died += words
    night = replace(night, alarms=rose, again=again, died=died)
    verdict, left = "GREEN" if night.green else "RED", [*again, *risen]
    by_world = {k: dict(f.by_world) for k, f in night.rows.items()}
    told = (night.worlds, verdict, night.counts(), seeds, left, by_world, rose, dealt, print_)
    keep(root, [*nights, Past(at.isoformat(), *told)])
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
    alarms: tuple[str, ...] = ()  #: the rows new or doubled since the last night that ended
    again: tuple[str, ...] = ()  #: the rows an earlier red night left unexplained, seen again
    died: tuple[str, ...] = ()  #: told, never red: a night before with no verdict, the baseline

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

    def tens(self) -> int:
        """The worlds that held FIRST-LIGHT's run of days in a row, each holding every clause."""
        run = "1" * streak.NEEDED
        days = (map(frozenset(Clause).__eq__, w) for w in self.weeks.values())
        return sum(run in "".join(" 1"[held] for held in week) for week in days)

    def words(self) -> str:
        """One message, in plain English, for whoever must be told."""
        met = "; ".join(f"{fault.value}: {n}" for fault, n in self.met.items() if fault)
        idle = f" Rules that never held a line: {', '.join(self.idle)}." if self.idle else ""
        bare = f" NO SCENARIO for {', '.join(self.bare)}." if self.bare else ""
        broken = f" BROKEN: {'; '.join(self.broken)}." if self.broken else ""
        lapsed = "; ".join(f"{c.name} {n}" for c, n in self.lapsed().items() if n)
        clauses = f" Days a clause of a clean day failed: {lapsed}." if lapsed else ""
        clauses += f" Worlds that held ten counted days in a row: {self.tens()} of {self.worlds}."
        left = f" Left out until their first bar: {', '.join(self.left)}." if self.left else ""
        worse = f" RED BY NAME: {'; '.join(self.alarms)}." if self.alarms else ""
        worse += f" TOLD, NOT RED: {'; '.join(self.died)}." if self.died else ""
        if again := "; ".join(f"{k} ({self.rows[k].count})" for k in self.again):
            worse += f" STILL UNEXPLAINED since a red night, no rise and not cleared: {again}."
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
    for line, saved in sorted(archive.items(), key=lambda item: item[0].symbol):
        bars = _dealt(saved)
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
    stranger = f"{on:%Y%m%d}-stranger-{symbol}"
    mine = [f.quantity for f in book.fills(life.desk) if f.order_id == stranger]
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
    low = {x.symbol: b.low for x, bars in life.market.items() for b in bars if b.day == on}
    fx = {x.symbol: life.rates[x.currency] for x in life.market}
    gone = [
        s
        for s, f in held.items()
        if s in low
        and _past_the_limit(lines[s], f.price, min(f.quantity, shares[s]), low[s], fx[s], life.room)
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
