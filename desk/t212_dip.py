"""t212_dip - WHAT A FUND'S OWN ONE-MINUTE BARS SAY FOR HIS STOPS (his 21 and 22 Dec 2026): its
NORMAL DIP, the DIP_RANK of its last DIP_SESSIONS falls from the first half hour's high to the later
low; the latest GAP UP since he bought, an open GAP_UP or more over the last close; and whether a
jump may be a share split and not a gap, when no instruction may be given. The guidance to
come reads these. No broker, no clock and no file is asked here."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import ROUND_CEILING, Decimal
from itertools import pairwise

from desk import venues
from desk.lines import Line
from desk.spans import Timed
from desk.strategy_parts import ZERO
from desk.t212_track import APART

DIP_SESSIONS, DIP_RANK = 20, Decimal("0.8")  #: his 21 Dec: the 80th percentile of 20 sessions
DIP_LEAST = 10  #: fewer sessions than this measure no dip; under DIP_SESSIONS the count is told
HALF_HOUR = timedelta(minutes=30)
GAP_UP = Decimal("0.05")  #: an open this share or more over the last close is a gap up (his 21 Dec)
MAY_SPLIT = Decimal("1.5")  #: a rise this many times over may be a consolidation: DOUBT
HALF, NEAR_HALF = Decimal("0.5"), Decimal("0.1")  #: two for one, within a tenth
JUMPED = "times its last"  #: the words of a doubt that only bars can end
SAME_SPLIT = timedelta(days=5)  #: his account may show a recorded split some days off its date


@dataclass(frozen=True)
class Gap:
    """A gap up while he held: its day, the close before, its open, the highest high since."""

    day: date
    close: Decimal
    open: Decimal
    high: Decimal


def whole(line: Line, seen: Sequence[Timed], today: date) -> dict[date, list[Timed]]:
    """The one-minute bars of each session by day, less a day that broke off before its last half
    hour unless it is today. They start at a day's first trade: a late start is whole."""
    days: dict[date, list[Timed]] = {}
    for bar in seen:
        days.setdefault(bar.start.date(), []).append(bar)
    held = {}
    for day in venues.sessions(line.venue, min(days), max(days)) if days else ():
        at = venues.hours(line.venue, day)
        got = [b for b in days.get(day, ()) if at.open <= b.start <= at.auction]
        if got and (day == today or got[-1].start >= at.close - HALF_HOUR):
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


def gap_up(
    line: Line, days: dict[date, list[Timed]], since: date, today: date
) -> tuple[Gap | None, date | None]:
    """The latest gap up that can be seen of a session after the day he bought, up to today, and the
    newest such session, later than it, that could not be looked at: it is not held, or the one
    before it is not held whole. No gap and no such day means there was none."""
    held = sorted(days)
    after = max(since, held[-1] if held else since) + timedelta(days=1)
    unknown = max(venues.sessions(line.venue, after, today), default=None)
    for i, day in reversed(list(enumerate(held))):
        if day <= since:
            break
        before = held[i - 1] if i else None
        if before is None or len(venues.sessions(line.venue, before, day)) != 2:
            unknown = unknown or day
            continue
        close, opened = days[before][-1].close, days[day][0].open
        if opened >= close * (1 + GAP_UP):
            high = max(b.high for d in held[i:] for b in days[d])
            return Gap(day, close, opened, high), unknown
    return None, unknown


def steady(seen: Sequence[Timed]) -> list[Timed]:
    """The bars less any one APART times off both the bar before it and the one after: a bad print,
    which no split is, for a split lasts."""

    def off(bar: Timed, beside: Timed) -> bool:
        ends = (bar.high / beside.close, bar.low / beside.close)
        return any(not 1 / Decimal(APART) < x < APART for x in ends)

    last = len(seen) - 1
    return [
        bar
        for i, bar in enumerate(seen)
        if not (0 < i < last and off(bar, seen[i - 1]) and off(bar, seen[i + 1]))
    ]


def _splits(times: Decimal, overnight: bool) -> bool:
    """A price this many times its last may be a split: a rise of MAY_SPLIT, a fall of APART times,
    or, from one session to the next, a fall to about a half, which two for one is."""
    if overnight and abs(times - HALF) <= HALF * NEAR_HALF:
        return True
    return not 1 / Decimal(APART) < times < MAY_SPLIT


def one_unit(
    line: Line, seen: Sequence[Timed], price: Decimal, since: date, split: date | None, at: datetime
) -> tuple[Sequence[Timed], str]:
    """The bars since the line's last split or change of unit, and why the desk is in DOUBT, "" when
    it is not. A break the line records on its own days is known. While he held, a split seen in his
    account (`split`) that the line does not record is a doubt, whatever bars are held; so, for
    SAME_SPLIT days, is a jump that may be one (`_splits`), between two bars or from the last to the
    price now: a split and a gap up look alike, so no instruction is given from either. A split
    shows in his account within those days, so a jump older than them with none shown was real."""
    known = {day for day, _ in line.splits} | line.requoted
    real, first, jump = {day for day, _ in line.real_moves}, 0, ""
    today = venues.uk_time(at).date()
    if split and (split < since or any(abs(split - d) <= SAME_SPLIT for d in known if d <= today)):
        split = None  #: not his, or the account's own day for a split the line records
    shown = f"a share split shows in your account on {split}" if split else ""
    ends = [(b.start.date(), b.open, b.close) for b in seen]
    ends += [(today, price, price)] if seen else []
    for i, ((was, _, close), (day, opened, _)) in enumerate(pairwise(ends), 1):
        if was < (split or was) <= day:
            first = i
        if any(was < d <= day for d in known):
            first = i  #: known, and no answer to a jump before it
        elif day in real or today - day > SAME_SPLIT:
            continue
        elif _splits(opened / close, was < day):
            move = "a gap up" if opened > close else "a crash"
            told = f"the price went to {opened / close:.2f} {JUMPED} on {day}: {move} or a"
            his = day > since or i == len(seen)  #: after he bought, the price now always so
            first, jump = i, f"{told} share split" if his else ""
    return seen[first:], shown or jump
