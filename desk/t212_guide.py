"""t212_guide - WHERE HIS OWN STOPS SHOULD SIT (his 21 and 22 Dec 2026), worked out for a holding
of his on Trading 212, never traded on. After a GAP UP half is to be sold that day and the rest
trailed one normal dip under the highest high since, a level that only rises; a stop nearer than
one normal dip is TOO TIGHT; shares under no pending stop are UNPROTECTED. A 2 ATR trail is not
used: on these funds it sits 28 to 37% under the high. This module decides and remembers
(`Memory`, carried from look to look); desk.t212_words alone puts it to him, the raised trail too.
No broker, no clock and no file is asked here."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import Decimal

from desk import venues
from desk.lines import Line
from desk.spans import Timed
from desk.strategy_parts import ZERO
from desk.t212_dip import HALF_HOUR, Gap, gap_up, normal_dip, one_unit, steady, whole
from desk.t212_track import Holding

SPLIT_LEAST, SAME_PAID = Decimal("1.2"), Decimal("0.0005")  #: five for four, to 0.05%
STOP_STEP = Decimal("0.01")  #: a stop is raised, and a holding's part counted, in steps of 1%


@dataclass(frozen=True)
class Stops:
    """His pending sell stops on one holding: the highest level (0: none), and the shares sold."""

    level: Decimal = ZERO
    shares: Decimal = ZERO


@dataclass(frozen=True)
class Memory:
    """What the next look must know of this one, for one holding."""

    day: date  #: the UK day of the look
    start: Decimal  #: the shares held at that day's first look, and
    sure: bool  #: whether it came before the open, so no sale of the day is missed
    gap: date | None = None
    base: Decimal = ZERO  #: the shares held as the gap opened, or as the trail was hit
    half: bool = False  #: half is sold, or the price fell to a stop: half is not asked for again
    high: Decimal = ZERO  #: the highest high since the gap
    told: Decimal = ZERO  #: the trailing stop as told: raised by a STOP_STEP or more, never lowered
    out: bool = False  #: the price fell to it, and is not yet a STOP_STEP over it again
    over: date | None = None  #: the last gap whose trail was hit and then bought into: done with
    steps: tuple[tuple[datetime, Decimal], ...] = ()  #: each level of the trail, and when told
    done: Decimal = ZERO  #: the trail he was last told was hit
    shares: Decimal = ZERO  #: his shares at the last look, and
    cost: Decimal = ZERO  #: their cost, which only a buy or a split moves
    split: date | None = None  #: the day his account showed a split
    doubt: str = ""  #: why no instruction is given: the rest then stays as it was before
    plan: Decimal = ZERO  #: the agreed stop, as he was told it
    taken: int = 0  #: the take-profits of that plan he was told of, each once
    stop: Decimal = ZERO  #: his highest pending stop, and
    fair: Decimal = ZERO  #: the highest level one dip under a price since that stop was first seen


@dataclass(frozen=True)
class Guide:
    """A holding's guidance now; `stops` is None when unread: then nothing is said of them."""

    held: Holding
    price: Decimal
    dip: Decimal | None
    sessions: int  #: how many the dip was measured on
    gap: Gap | None
    sell: Decimal  #: shares to sell for half to be gone after today's gap; 0 when none
    stops: Stops | None
    aim: (
        Decimal | None
    )  #: where to set a stop: the one that counts, one dip under when none is known
    memory: Memory
    missing: tuple[str, ...]  #: what could not be measured, and why
    agreed: Decimal | None = None  #: the agreed stop of desk.t212_track
    crossed: tuple[Timed, Decimal] | None = None  #: a low between looks at the trail, and the trail

    @property
    def doubt(self) -> str:
        """Why the desk cannot tell a gap up from a split here: then it gives no instruction."""
        return self.memory.doubt

    @property
    def hit(self) -> bool:
        """The price is at or under the trailing stop: the rest is to be sold."""
        return self.memory.out and not self.doubt and self.memory.told > 0

    @property
    def bare(self) -> Decimal:
        """The shares under no pending stop, 0 when under a STOP_STEP of the holding or unread."""
        left = ZERO if self.stops is None else self.held.shares - self.stops.shares
        return left if left > STOP_STEP * self.held.shares else ZERO

    @property
    def tight(self) -> bool:
        """His stop sits nearer than one normal dip under every price since it was first seen."""
        if self.dip is None or self.stops is None or self.doubt:
            return False
        return self.price > self.stops.level > self.memory.fair

    @property
    def counts(self) -> Decimal:
        """THE ONE STOP THAT COUNTS for the holding, as he was told it, 0 when none is known: the
        trailing one after a gap up, else the agreed one. Every message takes its number here."""
        return self.memory.told or self.memory.plan

    @property
    def fallen(self) -> bool:
        """The price is at or under the agreed stop, no trailing one having taken its place."""
        return self.memory.out and not self.doubt and not self.memory.told

    @property
    def low(self) -> bool:
        """His own pending stop, as last read, is a STOP_STEP or more under the one that counts."""
        own = self.memory.stop
        return own > ZERO and own * (1 + STOP_STEP) <= self.counts


def _split(held: Holding, was: Memory, today: date) -> date | None:
    """The day a split shows in his account: his shares' cost went SPLIT_LEAST times up or down and
    what he paid for them in all did not move. A sale leaves the cost; a buy adds to what he paid;
    a holding bought anew for the same pounds is paid to the pound, not to the penny."""
    if not was.cost or not was.shares or was.day < held.since:
        return was.split
    paid = held.shares * held.cost / (was.shares * was.cost)
    times = max(held.cost / was.cost, was.cost / held.cost)
    return today if times >= SPLIT_LEAST and abs(paid - 1) <= SAME_PAID else was.split


def _carried(line: Line | None, was: Memory, today: date, split: date | None) -> Memory:
    """The look before in the unit of today: after a split, recorded or seen in his account, no
    level of it is a level now, so its trail and its stop are dropped whole."""
    known = {day for day, _ in line.splits} | line.requoted if line else set()
    if split != was.split or any(was.day < day <= today for day in known):
        return Memory(was.day, was.start, was.sure, split=split)
    return was


def _remembered(held: Holding, line: Line | None, was: Memory | None, at: datetime) -> Memory:
    """What this look starts from: the day's first shares, and a known gap with its trail, which
    a buy of the whole holding anew, or one after the trail was hit, ends."""
    today, venue = venues.uk_time(at).date(), line.venue if line else "LSE"
    trades = venues.sessions(venue, today, today) == (today,)
    new = Memory(today, held.shares, not trades or at < venues.hours(venue, today).open)
    if was is None:
        return replace(new, shares=held.shares, cost=held.cost)
    if was.day == today:
        new = replace(new, start=was.start, sure=was.sure)
    new = replace(new, over=was.over, shares=held.shares, cost=held.cost, split=was.split)
    if was.gap is None or was.gap <= held.since:
        return new
    if was.out and was.gap < today and held.shares > was.base * (1 + STOP_STEP):
        return replace(new, over=was.gap)
    was = replace(was, day=today, start=new.start, sure=new.sure)
    return replace(was, shares=held.shares, cost=held.cost)


def _gapped(now: Memory, gap: Gap | None, held: Holding) -> Memory:
    """The memory with a newer gap taken up, and whether half is gone: asked for once a gap."""
    last = max((d for d in (now.gap, now.over) if d), default=date.min)
    if gap is not None and gap.day > last:
        if now.out or now.told >= gap.open:  #: a trail he let pass is done with
            now = replace(now, told=ZERO, steps=(), done=ZERO, out=False)
        now = replace(now, gap=gap.day, base=now.start, half=False, high=ZERO)
    if now.gap != now.day or now.half:
        return now
    base = max(now.base, held.shares)
    return replace(now, base=base, half=held.shares <= base / 2 * (1 + STOP_STEP))


def _judged(now: Memory, was: Memory | None, stops: Stops | None, under: Decimal) -> Memory:
    """The memory with his highest pending stop and the level it may stand at: one dip under the
    highest price since it was first seen, or the level he was told before he moved it (the same
    day's when he had none), so a price that then falls never makes it TOO TIGHT."""
    if stops is None:
        return replace(now, stop=was.stop, fair=was.fair) if was else now
    before = ZERO
    if was is not None and (was.stop == stops.level or ZERO < stops.level <= was.fair):
        before = was.fair if was.stop or was.day == now.day else ZERO
    return replace(now, stop=stops.level, fair=max(under, now.told or now.plan, before))


def _agreed(
    now: Memory, was: Memory | None, held: Holding, agreed: Decimal | None, price: Decimal
) -> Memory:
    """The memory with the agreed stop as he was told it: raised by a STOP_STEP or more to a level
    under the price, never lowered, begun anew by a buy, which moves the cost. After a gap up it
    stays where it was: the plan's own lifts there are what sold him out on an ordinary dip."""
    same = was is not None and abs(was.cost - held.cost) <= held.cost * SAME_PAID
    kept, taken = (was.plan, was.taken) if was is not None and same else (ZERO, 0)
    rises = kept * (1 + STOP_STEP) <= (agreed or ZERO) < price and not now.out
    if agreed is None or kept and not rises:
        return replace(now, plan=kept, taken=taken)
    return replace(now, plan=kept if kept and now.gap is not None else agreed, taken=taken)


def _raised(
    now: Memory, high: Decimal, dip: Decimal, price: Decimal, at: datetime, least: Decimal
) -> Memory:
    """The trailing stop one normal dip under the high: raised by a new high alone, never by a dip
    measured anew, and only to a level under the price, or it is tried again at the next look: he
    is never told to sell at a level he was not given."""
    trail = max(high * (1 - dip), least)  #: it never starts under the stop he was told
    if now.told and not (high > now.high and trail >= now.told * (1 + STOP_STEP)):
        return replace(now, high=high)
    if trail >= price:
        return now
    return replace(now, high=high, told=trail, steps=(*now.steps, (at, trail)))


def _crossed(now: Memory, seen: Sequence[Timed]) -> tuple[Timed, Decimal] | None:
    """The first bar that fell to a trailing stop after he was told it, and that stop: the
    highest such stop he was not yet told of as hit; None when there is none."""
    found, passed = None, now.done
    for i, (at, stop) in enumerate(now.steps):
        until = now.steps[i + 1][0] if i + 1 < len(now.steps) else None
        lows = (b for b in seen if b.start >= at and (until is None or b.start < until))
        bar = next((b for b in lows if b.low <= stop), None) if stop > passed else None
        found = (bar, stop) if bar else found
    return found


def _hit(now: Memory, price: Decimal, shares: Decimal) -> Memory:
    """Whether the price is at the stop that counts, until it is a STOP_STEP over it; half is then
    no longer asked for. At a trailing one, the shares held and the level told are kept."""
    stop = now.told or now.plan
    out = price < stop * (1 + STOP_STEP) if now.out else ZERO < stop >= price
    now = replace(now, half=now.half or out and now.gap == now.day)
    if not out or not now.told:
        return replace(now, out=out)
    return replace(now, out=out, base=now.base if now.out else shares, done=now.told)


def guide(
    held: Holding,
    price: Decimal,
    line: Line | None,
    seen: Sequence[Timed],
    stops: Stops | None,
    agreed: Decimal | None,
    was: Memory | None,
    at: datetime,
) -> Guide:
    """A HOLDING'S GUIDANCE from its one-minute bars, his pending stops, the agreed stop of
    desk.t212_track when it is planned, and the look before."""
    today, missing = venues.uk_time(at).date(), list[str]()
    split = _split(held, was, today) if was else None
    dip, sessions, gap, doubt = None, 0, None, was.doubt if was else ""
    if line is None:
        missing.append("normal dip not known: not a line the desk keeps prices for")
    else:
        read, seen = bool(seen), steady(seen)
        seen, found = one_unit(line, seen, price, held.since, split, at)
        doubt = found if read else found or doubt  #: unread, a doubt stands
        days = whole(line, seen, today)
        try:
            dip, sessions = normal_dip(line, days, today)
        except ValueError as err:  # reason: told to him by name; the gap and his stop go on
            missing.append(str(err))
        gap, unknown = gap_up(line, days, held.since, today)
        gap = None if doubt else gap
        if unknown == today and at >= venues.hours(line.venue, today).open + HALF_HOUR:
            missing.append(
                f"gap up not known: no bars to compare for {today}"
            )  #: older: a trail lost
    was = _carried(line, was, today, split) if was else None
    if doubt and was and was.cost:  #: nothing is forgotten, and nothing learnt, until it ends
        was, why = replace(was, doubt=doubt), tuple(missing)
        return Guide(held, price, dip, sessions, None, ZERO, stops, None, was, why, agreed)
    now = _gapped(_remembered(held, line, was, at), gap, held)
    first = was is None or not was.plan  #: then a trail starts of itself, under no older stop
    now = _agreed(now, was, held, agreed, price)
    if now.gap is not None and dip is not None:
        high = max(now.high, gap.high if gap else ZERO, price)
        now = _raised(now, high, dip, price, at, ZERO if first else now.plan)
    under = price * (1 - dip) if dip is not None else ZERO
    now = _judged(now, was, stops, under)
    now = _hit(replace(now, doubt=doubt), price, held.shares)
    aim = next(
        (x for x in (now.told or now.plan or under,) if ZERO < x < price and not doubt), None
    )
    sell = held.shares - now.base / 2 if now.gap == today and not now.half else ZERO
    low = None if now.out else _crossed(now, seen)
    return Guide(
        held, price, dip, sessions, gap, sell, stops, aim, now, tuple(missing), agreed, low
    )
