"""backfill_dollars - A LONDON DAY NEVER TAKEN IN DOLLARS. The free archive's close for a London
line is sometimes given in dollars; such a close never replaces the old desk's row, and one an
earlier run took is put back from its kept old row (`correction`)."""

from __future__ import annotations

from collections.abc import Collection, Sequence
from contextlib import closing
from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import bars, store
from desk.bars import Source
from desk.lines import Line
from desk.store import FX_STEP, JUMP, Bar
from desk.store_parts import pound_on, same_as_pound

#: The old desk's rows an archive bar replaced, kept in `correction`.
OLD_ROWS = (
    "SELECT at, open, high, low, close, volume FROM correction"
    " WHERE venue = ? AND symbol = ? AND span = ? AND source IN ({})"
)


def _dollars(line: Line, old: Bar, new: Bar, rates: store.Rates) -> bool:
    """The new close stands away from the old row by the day's pound rate, or by a jump no
    dividend makes: a pound line's close given in dollars, never the desk's own day. A dollar
    line's close is in dollars by right, so only the jump is asked of it (EWU, 25 Dec 2026)."""
    ratio = new.close / old.close
    pound = pound_on(rates, new.day) if (line.leverage, line.currency) == (1, "GBP") else None
    return same_as_pound(ratio, pound, FX_STEP) or not 1 / JUMP < ratio < JUMP


def _row_bar(at: int, o: str, h: str, low: str, c: str, volume: str) -> Bar:
    """A kept old row as a bar."""
    return Bar(date.fromordinal(at), Decimal(o), Decimal(h), Decimal(low), Decimal(c), int(volume))


def mend(
    path: Path, line: Line, held: Sequence[Bar], kinds: Collection[Source], rates: store.Rates
) -> list[str]:
    """The days an archive bar in dollars once replaced, put back from their kept old row."""
    with closing(bars.opened(bars.files(path)[bars.DAILY], reader=True)) as one:
        rows = one.execute(
            OLD_ROWS.format(",".join("?" * len(kinds))),
            (line.venue, line.symbol, bars.DAILY, *(k.value for k in kinds)),
        ).fetchall()
    now = {b.day: b for b in held}
    kept = [_row_bar(*row) for row in rows]
    back = [o for o in kept if o.day in now and _dollars(line, o, now[o.day], rates)]
    if back:
        with bars.writing(path, Source.ARCHIVE) as opened:
            opened.daily(line, back)
    return [f"{line.symbol}: {len(back)} dollar days mended from the old row"] if back else []


def not_dollars(
    line: Line,
    held: Sequence[Bar],
    answer: Sequence[Bar],
    old: set[date],
    rates: store.Rates,
    named: list[str],
) -> list[Bar]:
    """The archive's bars for the old days, less those in dollars (added to `named`: the old row
    stands)."""
    now = {b.day: b for b in held}
    given = [bar for bar in answer if bar.day in old]
    odd = [bar for bar in given if _dollars(line, now[bar.day], bar, rates)]
    named += [
        f"{line.symbol} {b.day}: archive close {b.close} in dollars, {now[b.day].close} stands"
        for b in odd
    ]
    return [bar for bar in given if bar not in odd]
