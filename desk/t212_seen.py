"""t212_seen - A HOLDING'S WHOLE STATE AT A LOOK, measured from its one-minute bars and his account
for desk.t212_one, which alone decides: the fund's normal dip, the latest gap up, a split seen or in
doubt, and a bar at his stop between two looks. No broker, no clock and no file is asked here."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime, timedelta
from decimal import Decimal

from desk import venues
from desk.lines import Line
from desk.spans import Timed
from desk.t212_dip import HALF_HOUR, gap_up, normal_dip, one_unit, steady, whole
from desk.t212_one import Mind, Seen
from desk.t212_track import Holding, Plan

SPLIT_LEAST, SAME_PAID = Decimal("1.2"), Decimal("0.0005")  #: five for four, to 0.05%
HIS_DAY = timedelta(hours=7, minutes=40)  #: his day begins with his morning table: he sleeps before
Pending = tuple[tuple[Decimal, Decimal], ...]


def session(at: datetime) -> date:
    """The London trading day he is in: the last one begun at 07:40 UK or before."""
    day = (venues.uk_time(at) - HIS_DAY).date()
    return max(venues.sessions("LSE", day - timedelta(days=10), day))


def _split(held: Holding, line: Line | None, was: Mind, today: date) -> date | None:
    """The day of the last split known. One recorded for the line counts; so does one in his
    account, where his shares' cost went SPLIT_LEAST times up or down and what he paid for them in
    all did not move: a sale leaves the cost, a buy adds to what he paid."""
    known = {day for day, _ in line.splits} | line.requoted if line else set()
    if new := [day for day in known if was.day < day <= today]:
        return max(new)
    if was.day < held.since:
        return was.split
    paid = held.shares * held.cost / (was.shares * was.cost)
    times = max(held.cost / was.cost, was.cost / held.cost)
    return today if times >= SPLIT_LEAST and abs(paid - 1) <= SAME_PAID else was.split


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
    split = _split(held, line, was, today) if was else None
    dip, gap, doubt = None, None, was.doubt if was else ""
    if line is None:
        missing.append(("dip", "its normal dip is not known: not a line the desk keeps prices for"))
        return Seen(at, day, held, price, stops, plan, missing=tuple(missing), split=split)
    read = bool(bars)
    bars, found = one_unit(line, steady(bars), price, held.since, split, at)
    doubt = found if read else found or doubt  #: with no bars read, a doubt stands
    days = whole(line, bars, today)
    try:
        dip, _ = normal_dip(line, days, today)
    except ValueError as err:  # reason: told to him by name; his stop and his gap go on
        missing.append(("dip", f"its {err}"))
    gap, unknown = gap_up(line, days, held.since, today)
    if unknown == today and at >= venues.hours(line.venue, today).open + HALF_HOUR:
        missing.append(("gap", "a gap up today cannot be seen: no bars to compare"))
    low = None if doubt else _touched(was, bars)
    return Seen(at, day, held, price, stops, plan, dip, gap, tuple(missing), doubt, split, low)
