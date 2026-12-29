"""fill_range - EACH PAPER FILL AT A PRICE ITS LINE NEVER TRADED AT THAT DAY (RB-1140).

Every recorded fill with a kept moment is set against the lowest and highest price of its line's
saved five-minute bars of that moment's day in UTC; a price at an edge is inside. One whose own
five minutes are not saved waits and is never called good. It only tells: no fill is changed,
left out or re-priced, and no order waits on it.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from desk import bars, book, keeper, order_times
from desk.bars_read import NeverHeld
from desk.lines import TRADED, Line
from desk.spans import Five


def _day(path: Path, line: Line, moment: datetime) -> tuple[Five, ...]:
    """The line's saved bars of the moment's day; none while the moment's own bar is not saved."""
    midnight = moment.replace(hour=0, minute=0, second=0, microsecond=0)
    own = moment.replace(minute=moment.minute // 5 * 5, second=0, microsecond=0)
    try:
        held = bars.five(path, line, midnight, midnight + timedelta(days=1))
    except (
        NeverHeld,
        FileNotFoundError,
    ):  # nothing to set it against: counted by the caller as waiting
        return ()
    return held if any(bar.start == own for bar in held) else ()


def told(home: Path) -> list[str]:
    """A line for each fill outside its day's range, then the count of checked and waiting."""
    moments = order_times.first_fills(home / "desk")
    by_symbol = {line.symbol: line for line in TRADED}
    named, checked, waiting = list[str](), 0, 0
    for fill in book.fills(home / "desk"):
        if (moment := moments.get(fill.order_id)) is None:
            continue
        held = _day(home / keeper.HOT, by_symbol[fill.symbol], moment)
        if not held:
            waiting += 1
            continue
        checked += 1
        low, high = min(bar.low for bar in held), max(bar.high for bar in held)
        if not low <= fill.price <= high:
            named.append(
                f"fill price never traded: order {fill.order_id}, {fill.symbol} filled at "
                f"{fill.price} on {moment.date()}, the day's low {low} and high {high}"
            )
    count = f"fill prices: {checked} checked, {len(named)} outside, {waiting} waiting"
    return [*named, count]
