"""t212_seen - A HOLDING'S WHOLE STATE AT A LOOK, measured from its one-minute bars and his account
for desk.t212_one, which alone decides: the fund's normal dip, the latest gap up, a split seen or in
doubt, and a bar at his stop between two looks. No broker, no clock and no file is asked here."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import date, datetime, timedelta
from decimal import Decimal

from desk import venues
from desk.lines import Line
from desk.spans import Timed
from desk.strategy_parts import ZERO
from desk.t212_dip import (
    HALF,
    HALF_HOUR,
    JUMPED,
    NEAR_HALF,
    SAME_SPLIT,
    _splits,
    gap_up,
    normal_dip,
    one_unit,
    steady,
    whole,
)
from desk.t212_one import Mind, Seen
from desk.t212_track import Holding, Plan

SPLIT_LEAST, SAME_PAID = Decimal("1.2"), Decimal("0.0005")  #: five for four, to 0.05%
PRICE_FAR = "the price is far from its last, and no bars are read to tell a split by"
HIS_DAY = timedelta(hours=7, minutes=40)  #: his day begins with his morning table: he sleeps before
Pending = tuple[tuple[Decimal, Decimal], ...]


def session(at: datetime) -> date:
    """The London trading day he is in: the last one begun at 07:40 UK or before."""
    day = (venues.uk_time(at) - HIS_DAY).date()
    return max(venues.sessions("LSE", day - timedelta(days=10), day))


def _until(at: datetime, day: date) -> date:
    """The last session a sale asked for now may be made in: the next one once this has closed."""
    if at < venues.hours("LSE", day).close:
        return day
    return min(venues.sessions("LSE", day + timedelta(days=1), day + timedelta(days=10)))


def _split(held: Holding, line: Line | None, was: Mind, today: date) -> tuple[date | None, str]:
    """The day of the last split known, and why one is in doubt. One in his account counts, where
    his shares' cost went SPLIT_LEAST times up or down and what he paid in all did not move: a sale
    leaves the cost, a buy adds to what he paid. Its day is the recorded one, where the line has one
    since the last look. A record his account does not show yet is a doubt for SAME_SPLIT days; one
    his account showed some days before is that same split."""
    days = {day for day, _ in line.splits} if line else set[date]()
    new = [day for day in days | (line.requoted if line else set()) if was.day < day <= today]
    if was.split:
        new = [day for day in new if abs(day - was.split) > SAME_SPLIT]
    day = max(new, default=was.split)
    if was.day < held.since:  #: another holding, sold since
        return day, ""
    if held.cost and was.cost:
        paid = held.shares * held.cost / (was.shares * was.cost)
        times = max(held.cost / was.cost, was.cost / held.cost)
        if times >= SPLIT_LEAST and abs(paid - 1) <= SAME_PAID:
            return day if new else today, ""
    if new and day in days and day and today - day <= SAME_SPLIT:
        told = f"a share split is recorded for {day}, and your account does not show it yet"
        return was.split, told
    return day, ""


def _far(price: Decimal, plan: Plan | str, was: Mind | None) -> bool:
    """Whether a price may be a split's where no bars tell: far from the last daily close, or about
    half his stop or less. A call to sell already made stands: that fall was seen begin."""
    if was and was.out and was.stop and price <= was.stop:
        return False
    half = was.stop * HALF * (1 + NEAR_HALF) if was and was.stop else ZERO
    return price <= half or isinstance(plan, Plan) and _splits(price / plan.last.close, True)


def _touched(was: Mind | None, bars: Sequence[Timed]) -> tuple[datetime, Decimal] | None:
    """The last bar at or under the stop he was told, begun after both that and the last touch."""
    if was is None or was.stop is None or was.since is None:
        return None
    after = max(was.since, was.to or was.since)
    lows = [b for b in bars if b.start > after and b.low <= was.stop]
    return (lows[-1].start, lows[-1].low) if lows else None


def seen(
    held: Holding,
    price: Decimal,
    line: Line | None,
    bars: Sequence[Timed],
    stops: Pending | None,
    plan: Plan | str,
    was: Mind | None,
    at: datetime,
) -> Seen:
    """THE STATE from what was read at this look and the mind of the one before; what could not be
    measured is named, never passed over."""
    today, day, missing = venues.uk_time(at).date(), session(at), list[tuple[str, str]]()
    split, waits = _split(held, line, was, today) if was else (None, "")
    dip, gap = None, None
    #: Only a jump between bars needs bars to end: any other doubt is worked out afresh.
    doubt = was.doubt if was and JUMPED in was.doubt else ""
    if line is None:
        missing.append(("dip", "its normal dip is not known: not a line the desk keeps prices for"))
        blank = Seen(at, day, held, price, stops, plan, missing=tuple(missing), split=split)
        return replace(blank, until=_until(at, day))
    read = bool(bars)
    bars, found = one_unit(line, steady(bars), price, held.since, split, at)
    doubt = waits or (found if read else found or doubt)  #: with no bars read, a doubt stands
    if not (read or doubt or split and today - split <= SAME_SPLIT) and _far(price, plan, was):
        doubt = PRICE_FAR
    days = whole(line, bars, today)
    try:
        dip, _ = normal_dip(line, days, today)
    except ValueError as err:  # reason: told to him by name; his stop and his gap go on
        missing.append(("dip", f"its {err}"))
    gap, unknown = gap_up(line, days, held.since, today)
    if unknown == today and at >= venues.hours(line.venue, today).open + HALF_HOUR:
        missing.append(("gap", "a gap up today cannot be seen: no bars to compare"))
    low = None if doubt else _touched(was, bars)
    got = Seen(at, day, held, price, stops, plan, dip, gap, tuple(missing), doubt, split, low)
    return replace(got, until=_until(at, day))
