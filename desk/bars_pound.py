"""The one judge of a dollar day on entry (RB-919): a pound fund's day that stands from the days
held either side by that day's pound rate is refused, whatever source those days came from. A
geared fund can truly move that far, so its traded day is judged beside its index's own move
times its gearing, and kept where no index is held (RB-1108)."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from desk.bars_schema import Source
from desk.lines import POLLED_LINES, POUND, Line
from desk.spans import DAILY
from desk.store import Bar
from desk.store_parts import BLIP, FX_FAR, FX_STEP, Rates, pound_on, same_as_pound

#: The close held on one day of one line (the pound's rate, or a day already held).
DAY_CLOSE = "SELECT close FROM bar WHERE venue = ? AND symbol = ? AND span = ? AND at = ?"


def by_the_pound(
    held: sqlite3.Connection, line: Line, at: int, bar: Bar, near: list[Decimal]
) -> str:
    """Why a pound line's day is a dollar day, or "": it stands from every close held
    beside it (`near`) by the pound's stored rate that day, up or down. A geared fund's traded day
    (see `geared_days`), another currency, a day with no neighbour or no stored rate is not
    judged."""
    if not near or line.currency != "GBP" or (line.leverage != 1 and bar.volume):
        return ""
    got = held.execute(DAY_CLOSE, (POUND.venue, POUND.symbol, DAILY, at)).fetchone()
    if got and all(same_as_pound(bar.close / close, Decimal(got[0]), FX_STEP) for close in near):
        return f"in dollars: the days held beside it moved by the pound's own rate, {got[0]}"
    return ""


#: A line's daily bars held from one day to another and not withdrawn.
HELD_ROWS = (
    "SELECT at, high, low, close FROM bar WHERE venue = ? AND symbol = ? AND span = ?"
    " AND at BETWEEN ? AND ? AND at"
    " NOT IN (SELECT at FROM withdrawn WHERE venue = ? AND symbol = ? AND span = ?)"
)
#: Whether a line holds any daily bar.
ANY = "SELECT 1 FROM bar WHERE venue = ? AND symbol = ? AND span = ? LIMIT 1"
UNSURE = "stands from the day before by about the pound's rate, and {}: cannot be told apart"
Held = Mapping[int, tuple[Decimal, Decimal, Decimal]]  #: each day's high, low and close


def _rows(held: sqlite3.Connection, venue: str, symbol: str, first: int, last: int) -> Held:
    key = (venue, symbol, DAILY)
    got = held.execute(HELD_ROWS, (*key, first, last, *key)).fetchall()
    return {at: (Decimal(high), Decimal(low), Decimal(close)) for at, high, low, close in got}


def _index(held: sqlite3.Connection, line: Line, first: int, last: int) -> tuple[Held, bool]:
    """The plain line on the geared one's index that holds most days, and whether it closes at the
    same moment: one of its own venue and currency, else the American share or fund."""
    plain = [x for x in POLLED_LINES if x.leverage == 1 and x.underlying == line.underlying]
    near = [x.symbol for x in plain if (x.venue, x.currency) == (line.venue, line.currency)]
    found = [_rows(held, line.venue, symbol, first, last) for symbol in near]
    if any(found):
        return max(found, key=len), True
    far = {x.symbol for x in plain if x.venue == "US"} | {line.underlying}
    return max((_rows(held, "US", s, first, last) for s in sorted(far)), key=len), False


def _expected(
    index: Held, close_alike: bool, factor: int, a: int, z: int, dollar: Decimal
) -> list[Decimal]:
    """The least and the most a geared line may have moved from day a to day z. An index that
    closes with it gives each day's move geared and compounded, with the pound's own move
    (`dollar`: the pound at z over the pound at a) taken out before the gearing and not; one that
    closes later gives the span of its prices over the hours the two closes stand in. None where
    a day is missing."""
    days = [d for d in range(a, z + 1) if d in index]
    if days[:1] != [a] or days[-1:] != [z]:
        return []
    if close_alike:
        moved = Decimal(1)
        for before, after in zip(days, days[1:], strict=False):
            moved *= 1 + factor * (index[after][2] / index[before][2] - 1)
        hedged = (1 + factor * (index[z][2] / index[a][2] * dollar - 1)) / dollar
        return sorted((moved, hedged)) if min(moved, hedged) > 0 else []

    def span(day: int) -> list[Decimal]:
        before = next((d for d in range(day - 1, day - BLIP, -1) if d in index), None)
        return [*index[day], *([] if before is None else [index[before][2]])]

    start, end = span(a), span(z)
    ends = (min(end) / max(start), max(end) / min(start))
    return sorted(max(Decimal("0.01"), 1 + factor * (move - 1)) for move in ends)


def _why(
    step: Decimal, rate: Decimal, expected: Sequence[Decimal], alike: bool, traded: bool
) -> str:
    """Why a geared line's step is no true move, or "". With no index a trade is the evidence."""
    if not expected:
        no_index = UNSURE.format("no index held says how far it moved")
        return no_index if not traded and same_as_pound(step, rate, FX_FAR) else ""
    low, high = expected
    dollars = f"in dollars: its index times its gearing moved otherwise, by the pound's {rate}"
    if alike:
        return dollars if all(same_as_pound(step / x, rate, FX_FAR) for x in expected) else ""
    could = [low <= x <= high for x in (step, step / rate, step * rate)]
    if not could[0] and any(could[1:]):
        return dollars
    both = could[0] and same_as_pound(step, rate, FX_FAR)
    return UNSURE.format("its index moved enough for either") if both else ""


@dataclass(frozen=True)
class _Week:
    """What a geared line's days are judged on: those given and held, its index and the pound."""

    factor: int
    new: Mapping[int, Decimal]
    old: Mapping[int, Decimal]
    index: Held
    alike: bool
    rates: Rates
    traded: frozenset[int]

    def strayed(self, prior: tuple[int, Decimal], at: int) -> str:
        """Why the day does not follow from the last one kept, before it or after, or ""."""
        (a, was), (z, now) = sorted((prior, (at, self.new[at])))
        first, rate = (pound_on(self.rates, date.fromordinal(d)) for d in (a, z))
        if first is None or rate is None or z - a >= BLIP:
            return ""
        moved = _expected(self.index, self.alike, self.factor, a, z, rate / first)
        return _why(now / was, rate, moved, self.alike, at in self.traded)

    def walk(self, days: Iterable[int]) -> dict[int, str]:
        """The days refused, each judged beside the last one kept in the order given."""
        out: dict[int, str] = {}
        prior: tuple[int, Decimal] | None = None
        for at in days:
            close = self.new.get(at, self.old.get(at))
            known = self.old.get(at) == close
            why = "" if known or prior is None else self.strayed(prior, at)
            if why:
                out[at] = why
            elif close is not None:
                prior = at, close
        return out


def geared_days(
    held: sqlite3.Connection, line: Line, given: Sequence[tuple[int, Bar]]
) -> dict[int, str]:
    """Each day given of a geared pound line that is not kept, and why: walked in day order, each
    beside the last day held or kept, so a run in dollars is refused whole and a first load is
    judged as a later day is. A first load's unit is that of the more days; as many of each, and
    none is kept. A day held as given, or one BLIP days or more after the last, is not judged."""
    new = {at: bar.close for at, bar in given}
    if line.currency != "GBP" or line.leverage == 1 or not new:
        return {}
    first, last = min(new) - BLIP, max(new) + BLIP
    old = {at: row[2] for at, row in _rows(held, line.venue, line.symbol, first, last).items()}
    pounds = _rows(held, POUND.venue, POUND.symbol, first, last)
    rates = {date.fromordinal(at): row[2] for at, row in pounds.items()}
    traded = frozenset(at for at, bar in given if bar.volume)
    week = _Week(line.factor, new, old, *_index(held, line, first, last), rates, traded)
    days = sorted({*new, *old})
    if old:
        turn = days.index(min(old))
        return week.walk(days[turn:]) | week.walk(days[turn::-1])
    forward, backward = week.walk(days), week.walk(days[::-1])
    if len(forward) != len(backward) or forward.keys() == backward.keys():
        return min(forward, backward, key=len)
    return dict.fromkeys(new, UNSURE.format("as many days stand in either unit"))


def first_load(
    held: sqlite3.Connection, line: Line, given: Iterable[tuple[int, Bar]]
) -> dict[int, str]:
    """On the first load of a line none of whose days is held, each day `by_the_pound` refuses
    beside the days given before and after it, as it would once they were held."""
    if held.execute(ANY, (line.venue, line.symbol, DAILY)).fetchone():
        return {}
    order = sorted(given, key=lambda row: row[0])
    sides = zip(order, order[1:], order[2:], strict=False)
    judged = {
        at: by_the_pound(held, line, at, bar, [before.close, after.close])
        for (_, before), (at, bar), (_, after) in sides
    }
    return {at: why for at, why in judged.items() if why}


def in_dollars(
    held: sqlite3.Connection, line: Line, given: Sequence[tuple[int, Bar]], source: Source
) -> dict[int, str]:
    """The days given that a pound line may hold in dollars: a geared one's by `geared_days`, a
    plain one's first load by `first_load`. The broker's own are not judged here: their unit is
    read from its listing, never guessed."""
    if source is Source.IBKR:
        return {}
    return first_load(held, line, given) | geared_days(held, line, given)
