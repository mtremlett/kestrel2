"""store_repair - a stretch of a line's daily bars spliced from two bases (O757: EWU, DBC, SGLN)
read again from one source, through the one writer, keeping each row it replaces first."""

from __future__ import annotations

import os
import sys
from collections.abc import Callable, Iterable, Sequence
from contextlib import closing, suppress
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from desk import bars, history, paper
from desk.bars_form import HOLDING, same
from desk.lines import CURRENCY, POUND, Line, held
from desk.store import Bar, Refused


@dataclass(frozen=True)
class Repaired:
    """What a repair did, or a trial would: each day changed, old close and new; each withdrawn."""

    changed: tuple[tuple[date, Decimal, Decimal], ...]
    unavailable: tuple[date, ...]


MOST_SILENT = 5
SPLICE_GAP = Decimal("0.25")  #: a join whose price moves more than this fraction is a splice
FEW = 5  #: sessions a dollar stretch may last, or lie from a line's first held day
OLD_DESK = "old desk"  #: every source the old desk's stores gave starts so


def spliced(store: Path, line: Line) -> tuple[tuple[date, date], ...]:
    """Each stretch, first old row to last, of a line's daily bars where the old desk's rows lie
    among another source's, or end beside a traded row more than a quarter away in price. A clean
    join, or one source alone, names none. Nothing is changed by asking."""
    key = (line.venue, line.symbol, bars.DAILY, 0, date.max.toordinal())
    with closing(bars.opened(bars.files(store)[bars.DAILY], reader=True)) as one:
        rows = sorted(one.execute(HOLDING, key))
    runs: list[list[int]] = []  #: each run of old rows, as indexes into rows
    for at, row in enumerate(rows):
        if row[6].startswith(OLD_DESK):
            if runs and runs[-1][-1] == at - 1:
                runs[-1].append(at)
            else:
                runs.append([at])
    if len(runs) > 1:
        return ((date.fromordinal(rows[runs[0][0]][0]), date.fromordinal(rows[runs[-1][-1]][0])),)

    def far(old: int, near: int) -> bool:
        """Whether the traded row at `near` stands over a quarter from the old close at `old`."""
        return 0 <= near < len(rows) and abs(Decimal(rows[near][4]) - Decimal(rows[old][4])) > (
            SPLICE_GAP * Decimal(rows[old][4])
        )

    return tuple(
        (date.fromordinal(rows[run[0]][0]), date.fromordinal(rows[run[-1]][0]))
        for run in runs
        if far(run[0], run[0] - 1) or far(run[-1], run[-1] + 1)
    )


def _closes(store: Path, line: Line) -> dict[date, Decimal]:
    """Every held daily close of a line, by day."""
    key = (line.venue, line.symbol, bars.DAILY, 0, date.max.toordinal())
    with closing(bars.opened(bars.files(store)[bars.DAILY], reader=True)) as one:
        held = sorted(one.execute(HOLDING, key))
    return {date.fromordinal(row[0]): Decimal(row[4]) for row in held}


def dollar_days(store: Path, line: Line) -> tuple[date, ...]:
    """Each day of a pound line whose close moves from the held day before by that day's stored
    pound rate, up or down, within 2 in 100: a day kept in dollars. None for any other line or a
    day with no rate. Nothing is changed by asking."""
    if line.currency != "GBP":
        return ()
    rates, closes = _closes(store, POUND), _closes(store, line)
    days = sorted(closes)
    return tuple(
        day
        for before, day in zip(days, days[1:], strict=False)
        if day in rates
        and closes[day] > 0
        and any(
            abs(ratio - rates[day]) <= Decimal("0.02") * rates[day]
            for ratio in (closes[before] / closes[day], closes[day] / closes[before])
        )
    )


def _stretch_days(store: Path, line: Line) -> tuple[date, ...]:
    """The dollar days of an unleveraged pound line that make a stretch: a fall within FEW sessions
    of its first held day, or a rise with a fall back within FEW sessions. A move that stays, or
    any move of a geared fund, is none."""
    if line.leverage != 1:
        return ()
    closes = _closes(store, line)
    days = sorted(closes)
    at = {day: n for n, day in enumerate(days)}
    moves = [(day, closes[days[at[day] - 1]] > closes[day]) for day in dollar_days(store, line)]
    kept: set[date] = set()
    for n, (day, falls) in enumerate(moves):
        if falls and at[day] <= FEW:
            kept.add(day)
        elif not falls:
            back = [d for d, f in moves[n + 1 :] if f and at[d] - at[day] <= FEW]
            kept.update([day, back[0]] if back else [])
    return tuple(sorted(kept))


def dollar_lines(store: Path) -> dict[tuple[str, str], tuple[date, ...]]:
    """Every held daily line the instrument master names a pound line, with its dollar days: one
    scan over the whole store, naming only the lines that have any. Nothing is changed."""
    query = "SELECT DISTINCT venue, symbol FROM bar WHERE span = ? ORDER BY venue, symbol"
    with closing(bars.opened(bars.files(store)[bars.DAILY], reader=True)) as one:
        names = [(row[0], row[1]) for row in one.execute(query, (bars.DAILY,))]
    found = {name: _stretch_days(store, held(*name)) for name in names if name[0] in CURRENCY}
    return {name: days for name, days in found.items() if days}


def dollar_stretches(store: Path, line: Line) -> tuple[tuple[date, date], ...]:
    """Each stretch of days a pound line was kept in dollars, first day to last: from its first
    held day when its first pound move is a fall, else from a rise by the day's pound rate to the
    day before the fall back. A stretch never closed by a fall is not named. Nothing is changed."""
    closes, rates = _closes(store, line), _closes(store, POUND)
    days = sorted(closes)
    moves = dollar_days(store, line)
    found: list[tuple[date, date]] = []
    start: date | None = None
    for n, day in enumerate(moves):
        previous = days[days.index(day) - 1]
        falls = closes[previous] > closes[day]
        if falls and start is None and n == 0:
            start = days[0]
        if falls and start is not None:
            found.append((start, previous))
            start = None
        elif not falls and rates[day] > 0:
            start = day
    return tuple(found)


class _Trial(Exception):
    """The end of a trial: raised so the round lands nothing."""


def _refuse(line: Line, days: Iterable[date], why: str) -> ValueError:
    """The refusal naming the line and its days; nothing was repaired."""
    return ValueError(
        f"{line.symbol} on {line.venue}: {', '.join(map(str, days))} {why}: nothing repaired"
    )


def _mended(
    round_: bars.Round, line: Line, held: dict[date, tuple[Any, ...]], given: list[Bar]
) -> list[Bar]:
    """The silent days of a pound line held in dollars: a stored close that, divided by the
    day's stored pound rate, stands within SPLICE_GAP of an answered neighbour while the close
    itself does not, turned into pounds at that rate; none for any other line or day."""
    if line.currency != "GBP" or not given or not held:
        return []
    rates = round_.held(POUND, min(held), max(held))
    mended: list[Bar] = []
    for day in sorted(set(held) - {bar.day for bar in given}):
        rate = Decimal(rates[day][3]) if day in rates else Decimal(0)
        near = min(given, key=lambda bar: abs((bar.day - day).days)).close
        close = Decimal(held[day][3])
        if rate > 0 and abs(close / rate - near) <= SPLICE_GAP * near < abs(close - near):
            ohlc = [(Decimal(x) / rate).quantize(Decimal("0.0001")) for x in held[day][:4]]
            mended.append(Bar(day, ohlc[0], ohlc[1], ohlc[2], ohlc[3], int(held[day][4])))
    return mended


def repair(
    store: Path,
    line: Line,
    first: date,
    last: date,
    answers: Iterable[Bar],
    source: bars.Source = bars.Source.IBKR,
    dry: bool = False,
    over_broker: bool = False,
) -> Repaired:
    """The stretch first to last of a line's daily bars made the source's answers, in one round:
    an answered day takes its bar, the old row kept (bars.Round.daily); another source's day left
    unanswered is withdrawn, more than MOST_SILENT of them refused by name. An answer outside the
    stretch or refused by the writer lands nothing; `dry` tells all and lands nothing."""
    given = list(answers)
    outside = sorted(bar.day for bar in given if not first <= bar.day <= last)
    if outside or first > last:
        raise _refuse(line, outside or [first], f"outside {first} to {last}")
    days = {bar.day for bar in given}
    with suppress(_Trial), bars.writing(store, source) as round_:
        before = round_.held(line, first, last)
        silent = {d: row for d, row in before.items() if d not in days and row[5] != source.value}
        fixed = _mended(round_, line, silent, given)
        days |= {bar.day for bar in fixed}
        gone = sorted(set(silent) - days)
        if len(gone) > MOST_SILENT:
            raise _refuse(line, gone, "unanswered")
        over = [bar.day for bar in given] if over_broker else []
        round_.daily(line, given + fixed, withdrawn=gone, over_broker=over)
        after = round_.held(line, first, last)
        refused = sorted(d for d in days if d not in after or after[d][5] != source.value)
        if refused:
            raise _refuse(line, refused, "refused")
        moved = (d for d in sorted(before) if not same(before[d][:5], after[d][:5]))
        told = tuple((d, Decimal(before[d][3]), Decimal(after[d][3])) for d in moved)
        if dry:
            raise _Trial
    return Repaired(told, tuple(gone))


Ask = Callable[[Line, date, date], Sequence[Bar]]  #: the source's bars of a line, first to last day


def _broker(home: Path, now: datetime) -> Ask:
    """The broker's daily bars of a stretch, in the line's currency; a refusal is an error."""
    door = paper.Door(history.CLIENT)

    def ask(line: Line, first: date, last: date) -> Sequence[Bar]:
        got = history.gather((line,), last + timedelta(1), first, now)
        answer = history.priced(home, now, got, door)[line]
        if isinstance(answer, Refused):
            raise ValueError(f"{line.symbol}: the broker refused: {answer.reason}")
        return answer

    return ask


UNIT_GAP = Decimal(3)  #: a close over this many times, or under its Nth part, is in another unit


def _off(close: Decimal, near: Iterable[Decimal]) -> bool:
    """Whether a close stands over UNIT_GAP times, or under its Nth part, of every close in
    `near`; false when `near` is empty."""
    near = list(near)
    high = bool(near) and all(close > UNIT_GAP * n for n in near)
    return high or (bool(near) and all(close * UNIT_GAP < n for n in near))


def in_archive_unit(store: Path, line: Line, answers: Sequence[Bar]) -> list[Bar]:
    """The archive's answers for the days where the broker's held bar stands in another unit than
    the archive's rows either side of it; an answer itself in another unit is refused by name. A
    broker's day in the neighbours' unit, or a day the broker does not hold, is left out."""
    key = (line.venue, line.symbol, bars.DAILY, 0, date.max.toordinal())
    with closing(bars.opened(bars.files(store)[bars.DAILY], reader=True)) as one:
        rows = sorted(one.execute(HOLDING, key))
    sound = [(row[0], Decimal(row[4])) for row in rows if row[6] == bars.Source.ARCHIVE.value]
    kept: list[Bar] = []
    for bar in answers:
        at = bar.day.toordinal()
        mine = [row for row in rows if row[0] == at and row[6] != bars.Source.ARCHIVE.value]
        near = [c for d, c in sound if d < at][-1:] + [c for d, c in sound if d > at][:1]
        if mine and _off(Decimal(mine[0][4]), near):
            if _off(bar.close, near):
                raise _refuse(line, [bar.day], "in the archive stands in another unit itself")
            kept.append(bar)
    return kept


def _put_back(
    store: Path, line: Line, span: tuple[date, date], answers: list[Bar], archive: bool, write: bool
) -> Repaired:
    """The repair of a stretch; told ARCHIVE, only the broker's days in another unit, each day
    alone so that no other day of the stretch is withdrawn."""
    if not archive:
        return repair(store, line, *span, answers, dry=not write)
    ours = in_archive_unit(store, line, answers)
    ones = [
        repair(store, line, b.day, b.day, [b], bars.Source.ARCHIVE, not write, True) for b in ours
    ]
    return Repaired(tuple(c for one in ones for c in one.changed), ())


def _asked(ask: Ask, line: Line, first: date, last: date) -> list[Bar]:
    """The source's bars of the stretch; an empty answer is an error."""
    answers = list(ask(line, first, last))
    if not answers:
        raise ValueError(f"{line.symbol}: the source answered no day from {first} to {last}")
    return answers


def _flags(argv: Sequence[str]) -> tuple[bool, bool] | None:
    """(ARCHIVE told, WRITE told) of the words after the last day; None for any other words."""
    words = list(argv[3:])
    archive = words[:1] == ["ARCHIVE"]
    words = words[archive:]
    return (archive, bool(words)) if len(argv) >= 3 and words in ([], ["WRITE"]) else None


def main(store: Path, argv: Sequence[str], ask: Ask) -> int:
    """`SYMBOL FIRST LAST [ARCHIVE] [WRITE]`: the stretch asked of the source and each day it would
    change printed with its old and new close; written only when told WRITE. ARCHIVE after the
    last day puts back from the free archive only the broker's days in another unit. 1 on a symbol
    the store holds in no venue or two (before anything is asked), an empty
    answer or a refusal, the store unchanged."""
    if list(argv) == ["SCAN"]:
        for (venue, symbol), days in dollar_lines(store).items():
            sys.stdout.write(f"DOLLAR DAYS {venue} {symbol}: {' '.join(map(str, days))}\n")
        return 0
    flags = _flags(argv)
    if flags is None:
        sys.stderr.write("USAGE: SYMBOL FIRST LAST [ARCHIVE] [WRITE]\n")
        return 1
    archive, write = flags
    homes = [held(venue, argv[0]) for venue in CURRENCY if _closes(store, held(venue, argv[0]))]
    if len(homes) != 1:
        sys.stderr.write(f"UNKNOWN SYMBOL: {argv[0]} is held in {len(homes)} venues, not one\n")
        return 1
    line, first, last = homes[0], date.fromisoformat(argv[1]), date.fromisoformat(argv[2])
    try:
        answers = _asked(ask, line, first, last)
        if archive:
            answers = in_archive_unit(store, line, answers)
        done = _put_back(store, line, (first, last), answers, archive, write)
    except (ValueError, OSError, history.Busy) as err:
        sys.stderr.write(f"NOT REPAIRED: {err}\n")
        return 1
    verb = "CHANGED" if write else "WOULD CHANGE"
    for day, was, now in done.changed:
        sys.stdout.write(f"{verb} {line.symbol} {day}: {was} -> {now}\n")
    sys.stdout.write("".join(f"WITHDRAWN {line.symbol} {day}\n" for day in done.unavailable))
    return 0


if __name__ == "__main__":
    home = Path(os.environ["KESTREL2_DATA"])
    at = datetime.now(UTC)
    sys.exit(main(home / bars.LIVE, sys.argv[1:], _broker(home, at)))
