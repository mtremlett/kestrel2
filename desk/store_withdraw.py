"""store_withdraw - the days held in another unit, taken out of what is read (RB-854)."""

from __future__ import annotations

import os
import sys
from collections.abc import Iterable, Mapping, Sequence
from contextlib import closing
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from statistics import median

from desk import bars, history
from desk.lines import CURRENCY, Line, held
from desk.spans import SPANS, Five, Timed
from desk.store import Bar

UNIT_GAP = Decimal(3)  #: a close over this many times, or under its Nth part, is in another unit
NEAR_GAP = Decimal("1.8")  #: about double, or half, both its neighbours
NEAR_SIDES = Decimal("1.25")  #: the neighbours of such a day agree within a quarter
SHORT_RUN = 5  #: the longest run of such days
PENCE_LOW, PENCE_HIGH = Decimal(80), Decimal(125)  #: a hundredfold, 80 to 125 times, either way
WITHIN_HALF_HOUR = tuple(n for n, span in SPANS.items() if span.seconds <= 1800)  #: 30 minutes


def off(close: Decimal, near: Iterable[Decimal], gap: Decimal = UNIT_GAP) -> bool:
    """Whether a close is `gap` times or more, or at most its Nth part, of all `near`."""
    near = list(near)
    return bool(near) and (close >= gap * max(near) or close * gap <= min(near))


def levels_of(bars_read: Sequence[Bar], gap: Decimal) -> list[Sequence[Bar]]:
    """The days cut wherever a close is `gap` off the day before it."""
    at_ = range(1, len(bars_read))
    cuts = [at for at in at_ if off(bars_read[at].close, [bars_read[at - 1].close], gap)]
    return [bars_read[a:b] for a, b in zip([0, *cuts], [*cuts, len(bars_read)], strict=True)]


def returns(levels: Sequence[Sequence[Bar]], at: int, gap: Decimal) -> bool:
    """Whether a level stands off days either side of it that are in one unit."""
    if not 0 < at < len(levels) - 1:
        return False
    before, after = levels[at - 1][-1].close, levels[at + 1][0].close
    return not off(after, [before], gap) and all(
        off(b.close, [before, after], gap) for b in levels[at]
    )


def strays(
    bars_read: Sequence[Bar],
    first: date,
    last: date,
    known: set[date] | None = None,
    gap: Decimal = UNIT_GAP,
    agree: Decimal = UNIT_GAP,
    short: int | None = None,
) -> list[tuple[Decimal, Sequence[Bar]]]:
    """Each run of days from first to last in another unit, with its factor to the days around:
    off `gap` from both sides that agree within `agree`, at most `short` days long. The days in
    `known` (moved or split) are never named, nor is a run whose next day is one of them."""
    levels = levels_of(bars_read, gap)
    short = len(bars_read) if short is None else short
    found: list[tuple[Decimal, Sequence[Bar]]] = []
    start = 1
    while start < len(levels):
        end = start
        while returns(levels, end, gap):
            end += 1
        if end > start:
            sides = [levels[start - 1][-1].close, levels[end][0].close]
            runs = [r for r in levels[start:end] if all(off(b.close, sides, gap) for b in r)]
            sound = len(levels[start - 1]) + len(levels[end])
            if max(sides) <= agree * min(sides) and sum(map(len, runs)) < sound:
                found += [
                    (median(b.close for b in run) / median(sides), run)
                    for run in runs
                    if first <= run[0].day and run[-1].day <= last and len(run) <= short
                    if not (known or set()) & {*(b.day for b in run), levels[end][0].day}
                ]
        start = end + 1
    return found


def lone_opening(
    bars_read: Sequence[Bar], first: date, last: date, known: set[date]
) -> list[tuple[Decimal, Sequence[Bar]]]:
    """A line's single first day of history, from first to last, in another unit from every day
    after it: SHORT_RUN or more of one unit follow it, and no split or move is `known` there."""
    levels = levels_of(bars_read, UNIT_GAP)
    if len(levels) < 2 or len(levels[0]) != 1 or len(levels[1]) < SHORT_RUN:
        return []
    opening, after = levels[0][0], levels[1][0]
    if not first <= opening.day <= last or after.day in known:
        return []
    if not all(off(opening.close, [level[0].close]) for level in levels[1:]):
        return []
    return [(opening.close / after.close, levels[0])]


def _known(line: Line) -> set[date]:
    """The days a split, a real move or a change of quote is recorded on: never judged a unit."""
    return {d for d, _ in [*line.splits, *line.real_moves]} | line.requoted


def withdraw(store: Path, line: Line, first: date, last: date, write: bool) -> int:
    """Tell each stretch in another unit with its factor and days; written, its rows are kept."""
    try:
        days = bars.daily(store, line)
        known = _known(line)
        found = [*lone_opening(days, first, last, known), *strays(days, first, last)]
        found = found or strays(days, first, last, known, NEAR_GAP, NEAR_SIDES, SHORT_RUN)
        if not found:
            sys.stderr.write(
                f"NOT REPAIRED: {line.symbol}: no stretch from {first} to {last} stands in another"
                " unit, or about double, from the days either side: nothing withdrawn\n"
            )
            return 1
        if write:
            with bars.writing(store, bars.Source.IBKR) as round_:
                round_.daily(line, [], withdrawn=[bar.day for _, run in found for bar in run])
    except (ValueError, OSError, history.Busy) as err:
        sys.stderr.write(f"NOT REPAIRED: {err}\n")
        return 1
    verb = "WITHDRAWN" if write else "WOULD WITHDRAW"
    for factor, run in found:
        sys.stdout.write(f"FACTOR {line.symbol}: x{factor:.3f} of the days either side\n")
        for bar in run:
            sys.stdout.write(f"{verb} {line.symbol} {bar.day}: {bar.close}\n")
    return 0


def _hundredfold(price: Decimal, close: Decimal) -> bool:
    """Whether a price stands a hundredfold off a close, 80 to 125 times either way (both > 0)."""
    return (PENCE_LOW * close <= price <= PENCE_HIGH * close) or (
        PENCE_LOW * price <= close <= PENCE_HIGH * price
    )


def _within(price: Decimal, close: Decimal) -> bool:
    """Whether a price stands within three times of a close, either way (both > 0)."""
    return price <= UNIT_GAP * close and close <= UNIT_GAP * price


def pence_stretches(
    closes: Mapping[date, Decimal],
    spans: Mapping[str, Sequence[Five | Timed]],
    known: set[date],
) -> tuple[list[tuple[str, date, Decimal, Sequence[Five | Timed]]], list[tuple[date, str]]]:
    """The span-days in pence: all their bars a hundredfold off that day's daily close, and
    another span of the day within three times of it, with the day's close and bars. Also each
    (day, span) not judged: no daily close held or a recorded split, move or change of quote, or
    a hundredfold bar the rule does not name (a mixed span, or no sound span beside it)."""
    by_day: dict[date, dict[str, list[Five | Timed]]] = {}
    for span, got in spans.items():
        for bar in got:
            by_day.setdefault(bar.start.date(), {}).setdefault(span, []).append(bar)
    found: list[tuple[str, date, Decimal, Sequence[Five | Timed]]] = []
    undecided: list[tuple[date, str]] = []
    for day, per_span in sorted(by_day.items()):
        close = closes.get(day)
        if close is None or day in known:
            undecided += [(day, span) for span in per_span]
            continue
        prices = {span: [bar.close for bar in got] for span, got in per_span.items()}
        for span, got in per_span.items():
            hit = [p for p in prices[span] if _hundredfold(p, close)]
            if not hit:  # the span reads as the close does, or as a real move
                continue
            others = [other for other in prices if other != span]
            if len(hit) == len(prices[span]) and any(
                all(_within(p, close) for p in prices[other]) for other in others
            ):
                found.append((span, day, close, got))
            else:  # a hundredfold bar the rule does not name: said, never left silent
                undecided.append((day, span))
    return found, undecided


def _held_bars(store: Path, line: Line) -> dict[str, list[Five | Timed]]:
    """A line's bars of each span up to 30 minutes, as read (a withdrawn moment is not read)."""
    since, until = bars.EPOCH, datetime(9999, 1, 1, tzinfo=UTC)
    out: dict[str, list[Five | Timed]] = {}
    for span in WITHIN_HALF_HOUR:
        try:
            got = (
                bars.five(store, line, since, until)
                if span == bars.FIVE
                else bars.timed(store, line, span, since, until)
            )
        except LookupError:  # the store holds nothing of this span for the line
            continue
        if got:
            out[span] = list(got)
    return out


def _pound_lines(store: Path) -> list[Line]:
    """Every ungeared pound line holding daily bars."""
    query = "SELECT DISTINCT venue, symbol FROM bar WHERE span = ? ORDER BY venue, symbol"
    with closing(bars.opened(bars.files(store)[bars.DAILY], reader=True)) as one:
        names = [(row[0], row[1]) for row in one.execute(query, (bars.DAILY,))]
    lines = [held(venue, symbol) for venue, symbol in names if venue in CURRENCY]
    return [line for line in lines if line.currency == "GBP" and line.leverage == 1]


Found = dict[Line, list[tuple[str, date, Decimal, Sequence[Five | Timed]]]]


def _in_pence(store: Path) -> Found:
    """Each pound line's span-days held in pence; each span-day not judged is said."""
    found: Found = {}
    for line in _pound_lines(store):
        closes = {b.day: b.close for b in bars.daily(store, line) if b.close > 0}
        stretches, undecided = pence_stretches(closes, _held_bars(store, line), _known(line))
        for day, span in undecided:
            sys.stdout.write(
                f"NOT JUDGED {line.symbol} {day} {span}: left as read; a hundredfold off the"
                " close, or no close held, and not named\n"
            )
        if stretches:
            found[line] = stretches
    return found


def _mark(store: Path, found: Found) -> None:
    """Each judged span's moments marked withdrawn, in one round: all of them or none."""
    with bars.writing(store, bars.Source.IBKR) as round_:
        for line, stretches in found.items():
            for span, _, _, got in stretches:
                round_.unread(line, span, [bar.start for bar in got])


def _tell_pence(found: Found, write: bool) -> None:
    """Each line, day, span and count in pence, and the total, said."""
    verb = "WITHDRAWN" if write else "WOULD WITHDRAW"
    for line, stretches in found.items():
        for span, day, close, got in stretches:
            factor = median(bar.close for bar in got) / close
            sys.stdout.write(
                f"{verb} {line.symbol} {day} {span}: {len(got)} bars, x{factor:.1f} the close\n"
            )
    total = sum(len(got) for stretches in found.values() for _, _, _, got in stretches)
    sys.stdout.write(f"PENCE: {total} bars on {len(found)} lines, {verb.lower()}\n")


def pence(store: Path, write: bool) -> int:
    """Tell every pound line's span-days held in pence; written, their moments are marked
    withdrawn in both databases, all or none, and no row is kept from being read again."""
    try:
        found = _in_pence(store)
        if write:
            _mark(store, found)
    except (ValueError, OSError, history.Busy) as err:
        sys.stderr.write(f"NOT REPAIRED: {err}\n")
        return 1
    _tell_pence(found, write)
    return 0


def main(store: Path, argv: Sequence[str]) -> int:
    """`PENCE [WRITE]`: the pence days told; written only when told WRITE. 1 on any other words."""
    if list(argv) not in (["PENCE"], ["PENCE", "WRITE"]):
        sys.stderr.write("USAGE: PENCE [WRITE]\n")
        return 1
    return pence(store, len(argv) == 2)


if __name__ == "__main__":
    sys.exit(main(Path(os.environ["KESTREL2_DATA"]) / bars.LIVE, sys.argv[1:]))
