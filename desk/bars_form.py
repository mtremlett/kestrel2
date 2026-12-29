"""bars_form - THE ONE FORM a bar enters the fast store in, split from desk/bars.py (B4): every
price is rounded once, half to even, to PLACES decimals and kept as that text, so the archive's
float (760.0700073242188) and the broker's text (760.0700) are one bar. A held day is changed only
when its prices or volume differ as numbers; the same answer given twice changes nothing."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Sequence
from datetime import date
from decimal import ROUND_HALF_EVEN, Decimal
from typing import Any

from desk.bars_parts import BROKER_FIVES, NOTE, RESTORE, WITHDRAW
from desk.bars_schema import RANKED, Source

HOLDING = (
    "SELECT at, open, high, low, close, volume, source FROM bar"
    " WHERE venue = ? AND symbol = ? AND span = ? AND at >= ? AND at <= ?"
)
PLACES = Decimal("0.0001")  #: the store's one price grid: a ten-thousandth of the currency

Row = tuple[str, str, str, str, int]  #: open, high, low, close as text, and the volume


def form(price: Decimal) -> str:
    """A price in the store's one form."""
    return str(price.quantize(PLACES, ROUND_HALF_EVEN))


def entered(bar: Any) -> Row:
    """A bar (daily, five-minute or any span) as it enters: its prices in the one form."""
    return form(bar.open), form(bar.high), form(bar.low), form(bar.close), bar.volume


def same(held: Sequence[str | int], given: Row) -> bool:
    """A held bar's prices and volume are the given bar's, whatever form the held text is in."""
    prices = [Decimal(p).quantize(PLACES, ROUND_HALF_EVEN) for p in held[:4]]
    return prices == [Decimal(p) for p in given[:4]] and held[4] == given[4]


def _holding(
    held: sqlite3.Connection, key: tuple[str, str, str], ats: Sequence[int]
) -> dict[int, tuple[Any, ...]]:
    """The rows held for a line's span between the first and last of the days given, marked
    withdrawn or not."""
    lo, hi = min(ats, default=0), max(ats, default=0)
    return {r[0]: r for r in held.execute(HOLDING, (*key, lo, hi))}


def _barred(source: str, now: dict[int, tuple[Any, ...]]) -> set[int]:
    """The days a write from `source` may not take: the archive never replaces a day the broker
    holds (B3: IBKR first, the archive fills gaps only), withdrawn or not."""
    if source != RANKED[1].value:
        return set()
    return {at for at, r in now.items() if r[6] == RANKED[0].value}


def barred(
    held: sqlite3.Connection, source: str, key: tuple[str, str, str], ats: Sequence[int]
) -> set[int]:
    """Of the days given, those a daily write from `source` may not take (see `_barred`)."""
    return _barred(source, _holding(held, key, ats)) & set(ats)


def repeated(
    held: sqlite3.Connection,
    source: Source,
    key: tuple[str, str, str],
    bars: Sequence[tuple[int, Any]],
) -> set[int]:
    """Of the days given, those a source other than the broker only says over again: the prices
    and volume are the ones already held, whichever source gave them."""
    if source in BROKER_FIVES:
        return set()
    now = _holding(held, key, [at for at, _ in bars])
    return {at for at, b in bars if at in now and same(now[at][1:6], entered(b))}


def marked(
    held: sqlite3.Connection,
    key: tuple[str, str, str],
    given: set[int],
    kept: set[int],
    restored: Iterable[date],
    withdrawn: Iterable[date],
) -> None:
    """The withdrawn marks after a daily write, all or none: lifted from the days given, save
    those in `kept` (refused, or only said over again), and from the days restored; set on the
    days withdrawn that were not given."""
    back = (given - kept) | {day.toordinal() for day in restored}
    gone = {day.toordinal() for day in withdrawn} - given
    held.execute("SAVEPOINT marks")
    try:
        held.executemany(RESTORE, ((*key, at) for at in sorted(back)))
        held.executemany(WITHDRAW, ((*key, at) for at in sorted(gone)))
    except BaseException:
        held.execute("ROLLBACK TO marks")
        raise
    held.execute("RELEASE marks")


def restated(
    held: sqlite3.Connection,
    source: str,
    key: tuple[str, str, str],
    prices: list[tuple[int, Row]],
    rows: list[tuple[Any, ...]],
    over: bool = False,
) -> list[tuple[Any, ...]]:
    """The rows of a daily write that change something. A held day whose prices or volume differ
    is copied into `correction`; one the same under the same source is not written at all. The
    archive never replaces a day the broker holds (B3: IBKR first, the archive fills gaps only)."""
    now = _holding(held, key, [at for at, _ in prices])
    barred = set() if over else _barred(source, now)
    prices = [(at, p) for at, p in prices if at not in barred]
    rows = [r for r in rows if r[3] not in barred]
    moved = [(at, price) for at, price in prices if at in now and not same(now[at][1:6], price)]
    held.executemany(NOTE, ((source, *key, at, *price) for at, price in moved))
    return [
        r
        for r in rows
        if r[3] in {at for at, _ in moved} or r[3] not in now or now[r[3]][6] != r[-1]
    ]
