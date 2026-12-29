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
from statistics import median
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
TAKEN_OUT = (
    "SELECT at FROM withdrawn WHERE venue = ? AND symbol = ? AND span = ? AND at >= ? AND at <= ?"
)
SPLICE_GAP = Decimal("0.25")  #: a join whose price moves more than this fraction is a splice
FEW_SESSIONS = 5  #: a stretch in dollars closes, or opens, within this many sessions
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
    """Every daily close of a line that is read, by day: a withdrawn row is not."""
    key = (line.venue, line.symbol, bars.DAILY, 0, date.max.toordinal())
    with closing(bars.opened(bars.files(store)[bars.DAILY], reader=True)) as one:
        held = sorted(one.execute(HOLDING, key))
        gone = {row[0] for row in one.execute(TAKEN_OUT, key)}
    return {date.fromordinal(row[0]): Decimal(row[4]) for row in held if row[0] not in gone}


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


def _plain(store: Path) -> list[Line]:
    """Every line holding daily bars that the instrument master does not name geared."""
    query = "SELECT DISTINCT venue, symbol FROM bar WHERE span = ? ORDER BY venue, symbol"
    with closing(bars.opened(bars.files(store)[bars.DAILY], reader=True)) as one:
        names = [(row[0], row[1]) for row in one.execute(query, (bars.DAILY,))]
    lines = [held(*name) for name in names if name[0] in CURRENCY]
    return [line for line in lines if line.leverage == 1]


def spike_days(store: Path, line: Line) -> tuple[date, ...]:
    """Each day whose close stands over SPLICE_GAP above, or below, both the held day before and
    the held day after, while those two stand within it of each other. The first and last held
    days cannot be judged. Nothing is changed by asking."""
    closes = _closes(store, line)
    days = sorted(closes)
    found: list[date] = []
    for before, day, after in zip(days, days[1:], days[2:], strict=False):
        sides = (closes[before], closes[after])
        if abs(sides[1] - sides[0]) <= SPLICE_GAP * sides[0] and (
            closes[day] > (1 + SPLICE_GAP) * max(sides)
            or closes[day] < (1 - SPLICE_GAP) * min(sides)
        ):
            found.append(day)
    return tuple(found)


def dollar_lines(store: Path) -> dict[tuple[str, str], tuple[date, ...]]:
    """Every held daily line the instrument master names a plain pound fund, with its dollar days:
    one scan over the whole store, naming only the funds that hold a stretch kept in dollars. A
    rally that stays, a late crash and a geared fund are not named. Nothing is changed."""
    found = {
        (line.venue, line.symbol): dollar_days(store, line)
        for line in _plain(store)
        if dollar_stretches(store, line)
    }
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
        at = days.index(day)
        previous = days[at - 1]
        falls = closes[previous] > closes[day]
        if falls and start is None and n == 0 and at <= FEW_SESSIONS:
            start = days[0]
        if falls and start is not None:
            if at - days.index(start) <= FEW_SESSIONS + 1:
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
    keep: bool = False,
) -> Repaired:
    """The stretch first to last of a line's daily bars made the source's answers, in one round:
    an answered day takes its bar, the old row kept (bars.Round.daily); another source's day left
    unanswered is withdrawn, more than MOST_SILENT of them refused by name. An answer outside the
    stretch or refused by the writer lands nothing; `dry` tells all and lands nothing; `keep`
    leaves every unanswered day that is not turned into pounds as it stands."""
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
        gone = [] if keep else sorted(set(silent) - days)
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


def broker(home: Path, now: datetime) -> Ask:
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


def doubtful_days(store: Path, line: Line) -> tuple[date, ...]:
    """Each day of a pound line, geared or plain, on which no share changed hands and whose close
    stands from the mean of the days held either side by that day's stored pound rate, up or
    down, within 2 in 100. None for any other line, a day traded, or one with no rate or no
    neighbour on a side. Nothing is changed by asking."""
    if line.currency != "GBP":
        return ()
    key = (line.venue, line.symbol, bars.DAILY, 0, date.max.toordinal())
    with closing(bars.opened(bars.files(store)[bars.DAILY], reader=True)) as one:
        rows = sorted(one.execute(HOLDING, key))
    rates = _closes(store, POUND)
    found: list[date] = []
    for before, row, after in zip(rows, rows[1:], rows[2:], strict=False):
        day, close = date.fromordinal(row[0]), Decimal(row[4])
        mid = (Decimal(before[4]) + Decimal(after[4])) / 2
        if row[5] == 0 and day in rates and close > 0 and mid > 0:
            allowance = Decimal("0.02") * rates[day]
            if any(abs(ratio - rates[day]) <= allowance for ratio in (close / mid, mid / close)):
                found.append(day)
    return tuple(found)


def mend_doubtful(store: Path, line: Line, ask: Ask, write: bool = False) -> Repaired:
    """Each doubtful day (doubtful_days) asked of the broker alone, every answer in hand before
    anything is written: a day it gives takes the day, the old row kept; a day it has none for is
    withdrawn, kept and read by nothing. A refusal raises with nothing changed; unless `write`,
    it tells what it would change and changes nothing."""
    days = doubtful_days(store, line)
    answers = {day: list(ask(line, day, day)) for day in days}
    done = [repair(store, line, day, day, got, dry=not write) for day, got in answers.items()]
    changed = tuple(c for one in done for c in one.changed)
    return Repaired(changed, tuple(u for one in done for u in one.unavailable))


def _flags(argv: Sequence[str]) -> tuple[bool, bool] | None:
    """(ARCHIVE told, WRITE told) of the words after the last day; None for any other words."""
    words = list(argv[3:])
    archive = words[:1] == ["ARCHIVE"]
    words = words[archive:]
    return (archive, bool(words)) if len(argv) >= 3 and words in ([], ["WRITE"]) else None


def _scan(store: Path) -> int:
    """Each plain pound fund holding dollar days, then each plain line holding spike days,
    printed with them."""
    spikes = {(line.venue, line.symbol): spike_days(store, line) for line in _plain(store)}
    for label, named in (("DOLLAR", dollar_lines(store)), ("SPIKE", spikes)):
        for (venue, symbol), days in named.items():
            if days:
                sys.stdout.write(f"{label} DAYS {venue} {symbol}: {' '.join(map(str, days))}\n")
    return 0


def _levels(bars_read: Sequence[Bar]) -> list[Sequence[Bar]]:
    """The days cut wherever a close is in another unit than the day before it."""
    cuts = [
        at
        for at in range(1, len(bars_read))
        if _off(bars_read[at].close, [bars_read[at - 1].close])
    ]
    return [bars_read[a:b] for a, b in zip([0, *cuts], [*cuts, len(bars_read)], strict=True)]


def _returns(levels: Sequence[Sequence[Bar]], at: int) -> bool:
    """Whether a level stands off days either side of it that are in one unit."""
    if not 0 < at < len(levels) - 1:
        return False
    before, after = levels[at - 1][-1].close, levels[at + 1][0].close
    return not _off(after, [before]) and all(_off(b.close, [before, after]) for b in levels[at])


def _strays(
    bars_read: Sequence[Bar], first: date, last: date
) -> list[tuple[Decimal, Sequence[Bar]]]:
    """Each run of days from first to last in another unit, with the factor it stands from the
    days around it. Levels that come and go together are judged by the days outside them all:
    none unless those agree and outnumber the strays. A level that never comes back is no run,
    but for a single first day of history before FEW_SESSIONS or more days in one other unit."""
    levels = _levels(bars_read)
    found: list[tuple[Decimal, Sequence[Bar]]] = []
    if len(levels) > 1 and len(levels[0]) == 1 and len(levels[1]) >= FEW_SESSIONS:
        opening = levels[0][0]
        alone = all(_off(opening.close, [level[0].close]) for level in levels[1:])
        if alone and first <= opening.day <= last:
            found.append((opening.close / levels[1][0].close, levels[0]))
    start = 1
    while start < len(levels):
        end = start
        while _returns(levels, end):
            end += 1
        if end > start:
            sides = [levels[start - 1][-1].close, levels[end][0].close]
            runs = [r for r in levels[start:end] if all(_off(b.close, sides) for b in r)]
            sound = len(levels[start - 1]) + len(levels[end])
            if not _off(sides[1], sides[:1]) and sum(map(len, runs)) < sound:
                found += [
                    (median(b.close for b in run) / median(sides), run)
                    for run in runs
                    if first <= run[0].day and run[-1].day <= last
                ]
        start = end + 1
    return found


def _withdraw(store: Path, line: Line, first: date, last: date, write: bool) -> int:
    """Each stretch in another unit told with its factor and days, and only if `write` read by
    nothing from then on, its rows kept; no source is asked. 1 when there is none."""
    try:
        found = _strays(bars.daily(store, line), first, last)
        if not found:
            sys.stderr.write(
                f"NOT REPAIRED: {line.symbol}: no stretch from {first} to {last} stands in another"
                " unit from a day before it and a day after it: nothing withdrawn\n"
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


def _homes(store: Path, symbol: str) -> list[Line]:
    """The line of each venue whose daily bars hold the symbol."""
    return [held(venue, symbol) for venue in CURRENCY if _closes(store, held(venue, symbol))]


def _told(symbol: str, done: Repaired, write: bool) -> None:
    """Each day changed, old close and new, and each day withdrawn, printed."""
    verb = "CHANGED" if write else "WOULD CHANGE"
    for day, was, now in done.changed:
        sys.stdout.write(f"{verb} {symbol} {day}: {was} -> {now}\n")
    sys.stdout.write("".join(f"WITHDRAWN {symbol} {day}\n" for day in done.unavailable))


def _withdrawing(store: Path, argv: Sequence[str]) -> int:
    """`SYMBOL FIRST LAST WITHDRAW [WRITE]`: 1 on a wrong word or a symbol not in one venue."""
    homes = _homes(store, argv[0])
    if list(argv[4:]) not in ([], ["WRITE"]) or len(homes) != 1:
        sys.stderr.write("USAGE: SYMBOL FIRST LAST WITHDRAW [WRITE], the symbol in one venue\n")
        return 1
    first, last = date.fromisoformat(argv[1]), date.fromisoformat(argv[2])
    return _withdraw(store, homes[0], first, last, len(argv) == 5)


def _doubtful(store: Path, argv: Sequence[str], ask: Ask) -> int:
    """`SYMBOL DOUBTFUL [WRITE]`: the line's doubtful days asked of the broker; 1 on a refusal."""
    homes = _homes(store, argv[0])
    if len(homes) != 1 or list(argv[2:]) not in ([], ["WRITE"]):
        sys.stderr.write("USAGE: SYMBOL DOUBTFUL [WRITE], the symbol held in one venue\n")
        return 1
    write = len(argv) == 3
    try:
        done = mend_doubtful(store, homes[0], ask, write)
    except (ValueError, OSError, history.Busy) as err:
        sys.stderr.write(f"NOT REPAIRED: {err}\n")
        return 1
    _told(argv[0], done, write)
    return 0


def main(store: Path, argv: Sequence[str], ask: Ask) -> int:
    """`SYMBOL FIRST LAST [ARCHIVE | WITHDRAW] [WRITE]`: the stretch asked of the source, each day
    it would change printed with its old and new close; written only when told WRITE. ARCHIVE after
    the last day puts back from the free archive only the broker's days in another unit. WITHDRAW
    there instead asks no source and takes each stretch in another unit out of what is read. 1 on a
    symbol the store holds in no venue or two (before anything is asked), an empty answer or a
    refusal, the store unchanged."""
    if list(argv) == ["SCAN"]:
        return _scan(store)
    if argv[1:2] == ["DOUBTFUL"]:
        return _doubtful(store, argv, ask)
    if argv[3:4] == ["WITHDRAW"]:
        return _withdrawing(store, argv)
    flags = _flags(argv)
    if flags is None:
        sys.stderr.write("USAGE: SYMBOL FIRST LAST [ARCHIVE | WITHDRAW] [WRITE]\n")
        return 1
    archive, write = flags
    homes = _homes(store, argv[0])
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
    _told(line.symbol, done, write)
    return 0


if __name__ == "__main__":
    home = Path(os.environ["KESTREL2_DATA"])
    at = datetime.now(UTC)
    sys.exit(main(home / bars.LIVE, sys.argv[1:], broker(home, at)))
