"""fill_range - EACH PAPER FILL AT A PRICE ITS LINE NEVER TRADED AT THAT DAY (RB-1140).

Every recorded fill is set against the lowest and highest price of its line's saved five-minute
bars of its day in UTC; a price at an edge is inside. A fill's day is its kept moment's, and it
waits while that moment's own five minutes are not saved. With no kept moment (every stop sale)
it is the day the fill is booked for, and it waits until a later day's bar is saved. Waiting is
never good. It only tells: no fill is changed, left out or re-priced, and no order waits on it.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

from desk import bars, book, keeper, order_times
from desk.bars_read import NeverHeld
from desk.lines import TRADED, Line
from desk.spans import Five


def _bars(path: Path, line: Line, day: date, moment: datetime | None) -> tuple[Five, ...]:
    """The line's saved bars of the day; none while the moment's own bar is not saved or, with no
    moment, while no later day's is: half a day is never taken for the whole."""
    midnight = datetime.combine(day, time(), UTC)
    after = midnight + timedelta(days=1)
    try:
        held = bars.five(path, line, midnight, datetime.max.replace(tzinfo=UTC))
    except (
        NeverHeld,
        FileNotFoundError,
    ):  # nothing to set it against: counted by the caller as waiting
        return ()
    if moment is None:
        whole = any(bar.start >= after for bar in held)
    else:
        own = moment.replace(minute=moment.minute // 5 * 5, second=0, microsecond=0)
        whole = any(bar.start == own for bar in held)
    return tuple(bar for bar in held if bar.start < after) if whole else ()


def told(home: Path) -> list[str]:
    """A line for each fill outside its day's range, then the count of checked and waiting."""
    moments = order_times.first_fills(home / "desk")
    by_symbol = {line.symbol: line for line in TRADED}
    named, checked, waiting = list[str](), 0, 0
    for fill in book.fills(home / "desk"):
        moment = moments.get(fill.order_id)
        day = fill.day if moment is None else moment.date()
        line = by_symbol.get(fill.symbol)
        held = _bars(home / keeper.HOT, line, day, moment) if line else ()
        if not held:
            waiting += 1
            continue
        checked += 1
        low, high = min(bar.low for bar in held), max(bar.high for bar in held)
        if not low <= fill.price <= high:
            named.append(
                f"fill price never traded: order {fill.order_id}, {fill.symbol} filled at "
                f"{fill.price} on {day}, the day's low {low} and high {high}"
            )
    count = f"fill prices: {checked} checked, {len(named)} outside, {waiting} waiting"
    return [*named, count]
