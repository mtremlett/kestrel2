"""t212_guide - WHERE HIS OWN STOPS SHOULD SIT (his 21 and 22 Dec 2026), worked out for a holding
of his on Trading 212 and told to him, never traded on. A fund's NORMAL DIP is measured from its
own one-minute bars: the DIP_RANK of its last DIP_SESSIONS falls from the first half hour's high
to the later low. After a GAP UP he is told to sell half that day and to trail the rest one normal
dip under the highest high since, a level that only rises. A stop nearer than one normal dip is TOO
TIGHT; shares under no pending stop are UNPROTECTED. A 2 ATR trail is not used: on these funds it
sits 28 to 37% under the high. No broker, no clock and no file is asked here."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from decimal import ROUND_CEILING, ROUND_DOWN, Decimal

from desk import venues
from desk.lines import Line
from desk.spans import Timed
from desk.strategy_parts import ZERO
from desk.t212_track import APART, Holding, shown

DIP_SESSIONS, DIP_RANK = 20, Decimal("0.8")  #: his 21 Dec: the 80th percentile of 20 sessions
DIP_LEAST = 10  #: fewer sessions than this measure no dip; under DIP_SESSIONS the count is told
HALF_HOUR = timedelta(minutes=30)
GAP_UP = Decimal("0.05")  #: an open this share or more over the last close is a gap up (his 21 Dec)
STOP_STEP = Decimal("0.01")  #: a stop is raised, and a holding's part counted, in steps of 1%


@dataclass(frozen=True)
class Stops:
    """His pending sell stops on one holding: the highest level (0: none), and the shares sold."""

    level: Decimal = ZERO
    shares: Decimal = ZERO


@dataclass(frozen=True)
class Gap:
    """A gap up while he held: its day, the close before, its open, the highest high since."""

    day: date
    close: Decimal
    open: Decimal
    high: Decimal


@dataclass(frozen=True)
class Memory:
    """What the next look must know of this one, for one holding."""

    day: date  #: the UK day of the look
    start: Decimal  #: the shares held at that day's first look, and
    sure: bool  #: whether it came before the open, so no sale of the day is missed
    gap: date | None = None
    base: Decimal = ZERO  #: the shares held as the gap opened: half of these are to be sold
    trail: Decimal = ZERO  #: the trailing stop, only ever rising
    told: Decimal = ZERO  #: the trail as last told: told anew a STOP_STEP or more above it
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
    aim: Decimal | None  #: where the stop should sit, None when not known or not under the price
    memory: Memory
    missing: tuple[str, ...]  #: what could not be measured, and why

    @property
    def hit(self) -> bool:
        """The price is at or under the trailing stop: the rest is to be sold."""
        return self.gap is not None and self.price <= self.memory.trail

    @property
    def bare(self) -> Decimal:
        """The shares under no pending stop, 0 when under a STOP_STEP of the holding or unread."""
        left = ZERO if self.stops is None else self.held.shares - self.stops.shares
        return left if left > STOP_STEP * self.held.shares else ZERO

    @property
    def tight(self) -> bool:
        """His stop sits nearer than one normal dip under every price since it was first seen."""
        if self.dip is None or self.stops is None:
            return False
        return self.price > self.stops.level > self.memory.fair

    @property
    def rise(self) -> Decimal | None:
        """The level his pending stop should be raised to, None when within a STOP_STEP."""
        if self.stops is None or not self.stops.level or self.aim is None or self.hit:
            return None
        return self.aim if self.aim >= self.stops.level * (1 + STOP_STEP) else None


def whole(line: Line, seen: Sequence[Timed]) -> dict[date, list[Timed]]:
    """The one-minute bars of each session, oldest first, by day: a day that broke off before its
    last half hour is left out, unless it is the newest. The store's bars start at a day's first
    trade, so on a thin fund a day that starts late is whole."""
    days: dict[date, list[Timed]] = {}
    for bar in seen:
        days.setdefault(bar.start.date(), []).append(bar)
    held, newest = {}, max(days, default=None)
    for day in venues.sessions(line.venue, min(days), max(days)) if days else ():
        at = venues.hours(line.venue, day)
        got = [b for b in days.get(day, ()) if at.open <= b.start <= at.auction]
        if got and (day == newest or got[-1].start >= at.close - HALF_HOUR):
            held[day] = got
    return held


def normal_dip(line: Line, days: dict[date, list[Timed]], today: date) -> tuple[Decimal, int]:
    """THE FUND'S NORMAL DIP and the sessions it was measured on: of its last DIP_SESSIONS before
    today, the DIP_RANK (nearest rank, so a dip that was seen) of the falls from the first half
    hour's high to the later low, each a share of that high. A session with no trade in its first
    half hour has none. On fewer sessions the count is told; under DIP_LEAST it is refused."""
    falls = []
    for day, bars in days.items():
        after = venues.hours(line.venue, day).open + HALF_HOUR
        early = [b.high for b in bars if b.start < after]
        later = [b.low for b in bars if b.start >= after]
        if day < today and early and later:
            falls.append(max(max(early) - min(later), ZERO) / max(early))
    last = sorted(falls[-DIP_SESSIONS:])
    if len(last) < DIP_LEAST:
        raise ValueError(f"normal dip not known: {len(last)} sessions held, {DIP_LEAST} needed")
    rank = int((DIP_RANK * len(last)).to_integral_value(ROUND_CEILING))
    return last[rank - 1], len(last)


def gap_up(line: Line, days: dict[date, list[Timed]], since: date) -> Gap | None:
    """The latest gap up of a session after the day he bought, None when there is none. Only two
    sessions next to each other are compared, both whole."""
    held = sorted(days)
    for before, day in reversed(list(zip(held, held[1:], strict=False))):
        if day <= since or len(venues.sessions(line.venue, before, day)) != 2:
            continue
        close, opened = days[before][-1].close, days[day][0].open
        if opened >= close * (1 + GAP_UP):
            high = max(b.high for d in held if d >= day for b in days[d])
            return Gap(day, close, opened, high)
    return None


def one_unit(line: Line, seen: Sequence[Timed], price: Decimal) -> Sequence[Timed]:
    """The bars since the line's last split or change of unit, recorded or shown by a jump of
    APART times: a level from before it is no level now. Refused when the price itself is APART."""
    first = 0
    marks = {day for day, _ in line.splits} | line.requoted
    for i in range(1, len(seen)):
        was, now = seen[i - 1], seen[i]
        marked = any(was.start.date() < day <= now.start.date() for day in marks)
        if marked or not was.close / APART < now.open < was.close * APART:
            first = i
    if seen and not seen[-1].close / APART < price < seen[-1].close * APART:
        raise ValueError(f"the price {price} is in another unit than its bars")
    return seen[first:]


def _remembered(
    held: Holding, venue: str, was: Memory | None, at: datetime, gap: Gap | None, read: bool
) -> Memory:
    """This look's memory before its levels: the day's first shares, and the gap's own shares and
    trail, which stay as they were when the bars could not be read."""
    today = venues.uk_time(at).date()
    if was is not None and was.day == today:
        start, sure = was.start, was.sure
    else:
        trades = venues.sessions(venue, today, today) == (today,)
        start, sure = held.shares, not trades or at < venues.hours(venue, today).open
    new = Memory(today, start, sure)
    kept = was if was is not None and was.gap is not None and was.gap > held.since else new
    if gap is None:
        return new if read else replace(kept, day=today, start=start, sure=sure)
    base = max(kept.base if kept.gap == gap.day else start, held.shares)
    return replace(new, gap=gap.day, base=base, trail=kept.trail, told=kept.told)


def _judged(now: Memory, was: Memory | None, stops: Stops | None, under: Decimal) -> Memory:
    """The memory with his highest pending stop and the level it may stand at: one dip under the
    highest price since that stop was first seen, so a price that falls towards it, or a dip
    measured wider the next day, never makes a well set stop TOO TIGHT. Unread, both stay."""
    if stops is None:
        return replace(now, stop=was.stop, fair=was.fair) if was else now
    before = was.fair if was is not None and was.stop == stops.level else ZERO
    return replace(now, stop=stops.level, fair=max(under, now.trail, before))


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
    dip, sessions, gap, missing, days = None, 0, None, list[str](), None
    today = venues.uk_time(at).date()
    try:
        if line is None:
            raise ValueError("normal dip not known: not a line the desk keeps prices for")
        days = whole(line, one_unit(line, seen, price))
        gap = gap_up(line, days, held.since)
        dip, sessions = normal_dip(line, days, today)
    except ValueError as err:  # reason: told to him by name; his missing stop is told all the same
        missing.append(str(err))
    now = _remembered(held, line.venue if line else "LSE", was, at, gap, bool(days))
    if gap is not None and dip is not None:
        trail = max(now.trail, max(gap.high, price) * (1 - dip))
        told = trail if trail >= now.told * (1 + STOP_STEP) else now.told
        now = replace(now, trail=trail, told=told)
    under = price * (1 - dip) if dip is not None else None
    now = _judged(now, was, stops, under or ZERO)
    known = [now.told] if gap and now.told else [x for x in (agreed, under) if x]
    aim = next((x for x in sorted(known)[:1] if x < price), None)
    half = held.shares - now.base / 2 if gap is not None and gap.day == today else ZERO
    sell = half if half > STOP_STEP * held.shares else ZERO
    return Guide(held, price, dip, sessions, gap, sell, stops, aim, now, tuple(missing))


def level(value: Decimal, unit: str) -> str:
    """A stop to type, in Trading 212's own quote, cut down to its last decimal, so one typed as
    told is never found TOO TIGHT."""
    return shown(value.quantize(Decimal("0.0001" if unit == "GBX" else "0.01"), ROUND_DOWN), unit)


def said(g: Guide) -> dict[str, str]:
    """Each guidance state that stands now, by its key and the words he is told when it is new."""
    h, u, out = g.held, g.held.unit, {}
    name, price = h.ticker, shown(g.price, u)
    if g.missing:
        out[f"{h.isin} guide unread"] = f"T212 DATA: {name}: {'; '.join(g.missing)}"
    if g.hit:
        out[f"{h.isin} trail hit"] = (
            f"T212 TRAIL HIT: {name} {price} at or under its trailing stop"
            f" {level(g.memory.trail, u)}: sell the rest"
        )
    elif g.gap and g.sell:
        out[f"{h.isin} gap {g.gap.day}"] = (
            f"T212 GAP UP: {name} opened {shown(g.gap.open, u)}, {g.gap.open / g.gap.close - 1:.1%}"
            f" over its last close {shown(g.gap.close, u)}, now {price}: {_half(g)}"
        )
    if g.gap and g.rise is not None:
        out[f"{h.isin} trail {g.memory.told}"] = (
            f"T212 RAISE STOP: {name} {price}: raise the stop from {shown(g.memory.stop, u)}"
            f" to {level(g.rise, u)}, one normal dip ({_dip(g)}) under the high since its gap"
        )
    if g.tight:
        out[f"{h.isin} tight {g.memory.stop}"] = (
            f"T212 STOP TOO TIGHT: {name} {price}: your stop {shown(g.memory.stop, u)} is"
            f" {(g.price - g.memory.stop) / g.price:.1%} under the price, and this fund's normal"
            f" dip is {_dip(g)}: {_room(g)}"
        )
    if g.bare:
        out[f"{h.isin} unprotected"] = f"T212 UNPROTECTED: {name} {price}: {_bare(g)}"
    return out


def _dip(g: Guide) -> str:
    """The normal dip in words, with the sessions it was measured on when they are few."""
    if g.dip is None:
        return "not known"
    return f"{g.dip:.1%}" + (f" (of {g.sessions} sessions)" if g.sessions < DIP_SESSIONS else "")


def _half(g: Guide) -> str:
    """What to do on a gap up, with a warning when a sale of the morning may have been missed."""
    h = g.held
    rest = f", and a stop on the rest at {level(g.aim, h.unit)}" if g.aim and g.memory.told else ""
    unsure = "" if g.memory.sure else " (less any you have already sold since the open)"
    return f"SELL HALF now, {g.sell:.4f} of {h.shares:.4f} sh{unsure}{rest}"


def _room(g: Guide) -> str:
    """The nearest level that is not too tight, and what moving his stop there risks."""
    more = (g.memory.stop - g.memory.fair) * (g.held.shares - g.bare)
    return (
        "an ordinary dip would sell it; one normal dip under is"
        f" {level(g.memory.fair, g.held.unit)}, £{more:,.0f} more at risk"
    )


def _bare(g: Guide) -> str:
    """How many of his shares have no pending stop, and where one should sit."""
    h = g.held
    some = "no pending stop" if g.bare == h.shares else f"no pending stop on {g.bare:.4f} of its"
    where = f"; set one at {level(g.aim, h.unit)}" if g.aim is not None else ""
    return f"{some}{'' if g.bare == h.shares else f' {h.shares:.4f} sh'}{where}"
