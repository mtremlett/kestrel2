"""universe_history - THE RESEARCH BARS IN THE HISTORY DATABASE (R-RUNNER-221, 16 November 2026).
Research's daily bars were CSV files in grid/store, filled from Yahoo; the pound's noon rates
enter market_history.db through the one
writer, each bar keeping its source: a bar the store's shelf also holds (the Stooq matrices'
fill of a missing day) under Source.MATRIX_DAILY, every other under Source.ARCHIVE (Yahoo).
The bars were cleaned by the store when the CSV was written, so they are not judged again. Only
days the database holds no bar for are written, so a second run adds nothing and a bar already
in is never restated. A session with no bar is named, for quality-backfill, never invented.
`python -m lab.universe history` names the research list's missing sessions;
`python -m lab.universe_history shiller|monthend|monthprice|bills|index <table.csv>` lets in
Shiller's 1901 line, the month-end one (Welch-Goyal) and its price alone, the short rate, or the
S&P 500 index's daily closes from 1983. `opens <FUND>` changes nothing: it names each day an
American fund's opening price with dividends in is false."""

from __future__ import annotations

import os
import sys
from collections.abc import Callable, Iterable, Sequence
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from functools import partial
from pathlib import Path
from urllib.request import urlopen

from desk import bars, keeper_round, store, venues
from desk.bars import Source
from desk.lines import POUND, TAG, Line, held
from desk.rollup import Candle
from desk.store import ASTRAY, Bar
from lab import bills, shiller


def _kept(path: Path, line: Line) -> Sequence[Bar]:
    """The line's daily bars the database holds; none if the line was never written."""
    try:
        return bars.daily(path, line)
    except (LookupError, FileNotFoundError):  # a line never written holds nothing
        return ()


def _held(path: Path, line: Line) -> set[date]:
    """The days the database holds a bar of the line for."""
    return {bar.day for bar in _kept(path, line)}


def fill(path: Path, line: Line, source: Source, given: Iterable[Bar]) -> int:
    """The given bars on days the database holds none for, kept under the source; how many."""
    held = _held(path, line)
    new = [bar for bar in given if bar.day not in held]
    if not new:
        return 0
    with bars.writing(path, source) as opened:
        return opened.days(line, new)


FED = (
    "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DEXUSUK&cosd=1993-01-01"  #: keyless, public
)


def enter_noon(path: Path, table: str) -> int:
    """The pound's noon rates (FRED's DEXUSUK, a day a line `date,dollars`, a blank for a day with
    none) on the days before the archive's first pound, a series of its own kind, labelled as
    such: the archive gives the pound only from December 2003 (R-RUNGS-3). Nothing after that."""
    first = min(bar.day for bar in bars.daily(path, POUND))
    rows = (line.split(",") for line in table.splitlines()[1:])
    given = [(date.fromisoformat(day), Decimal(rate)) for day, rate in rows if rate]
    return fill(
        path, POUND, Source.FED_NOON, (Bar(d, r, r, r, r, 0) for d, r in given if d < first)
    )


def noon(path: Path) -> str:
    """The noon rates asked of FRED and let in; one line saying how many days."""
    with urlopen(FED, timeout=60) as answer:  # noqa: S310 - one fixed public address
        added = enter_noon(path, answer.read().decode("utf-8"))
    return f"the pound before the archive's: {added} noon-rate days added"


def _months(
    line: Line, source: Source, read: Callable[[str], Iterable[Candle]], path: Path, table: str
) -> int:
    """The table's monthly candles kept as the line's first-day bars, under the source; how many."""
    given = (Bar(c.start.date(), c.open, c.high, c.low, c.close, c.volume) for c in read(table))
    return fill(path, line, source, given)


def enter_bills(path: Path, table: str) -> int:
    """The US short-rate line from January 1901 (lab.bills) kept as a bar on the first day of
    each month, its rate the close, source Bills; only months none is held for; how many."""
    return fill(
        path,
        bills.RATE_LINE,
        Source.BILLS,
        (Bar(m.day, m.rate, m.rate, m.rate, m.rate, 0) for m in bills.monthly(table)),
    )


#: The S&P 500 index itself, never traded: its daily closes from 1983 sit as flat daily bars.
SPX_LINE = Line("SPX", "US", "USD", 1, underlying="S&P 500 index", source="archive")


def enter_index(path: Path, table: str) -> int:
    """The index's daily closes (a day a line `date,close`, a blank for a day with none) kept as
    flat bars under the archive; a US session between the table's first and last day it lacks is
    refused by its date; only days the database holds none for; how many."""
    head, *body = table.splitlines()
    if head.strip().lower() != "date,close":
        raise ValueError(f"universe_history: the index table's header is {head!r}, not date,close")
    rows = [line.split(",") for line in body if line.strip()]
    days = [date.fromisoformat(day) for day, close in rows if close.strip()]
    closes = [Decimal(close) for _, close in rows if close.strip()]
    if not days or len(set(days)) != len(days):
        raise ValueError("universe_history: the index table is empty or gives a day twice")
    for day, close in zip(days, closes, strict=True):
        if not close.is_finite() or close <= 0:
            raise ValueError(f"universe_history: the index close on {day} is {close}")
    for day in sorted(set(venues.sessions("US", min(days), max(days))) ^ set(days)):
        raise ValueError(f"universe_history: the index and the US sessions differ on {day}")
    given = dict(zip(days, closes, strict=True))
    return fill(
        path, SPX_LINE, Source.ARCHIVE, (Bar(d, c, c, c, c, 0) for d, c in sorted(given.items()))
    )


def _false_open(bar: Bar, raw: Bar | None, agree: Decimal) -> bool | None:
    """Whether the open with dividends in is outside its day, or does not stand to its close as the
    traded open does to the traded close; None where there is no traded open to judge it by."""
    if bar.open <= 0 or not bar.low <= bar.open <= bar.high:
        return True
    if raw is None or raw.open <= 0:
        return None
    return abs((bar.open * raw.close) / (bar.close * raw.open) - 1) > agree


def opens(path: Path, fund: str) -> str:
    """One line naming each day the American fund's open with dividends in is false, and apart
    from those each day with no traded open to judge it by; it reads only."""
    from lab.card_board import OPENS_AGREE  # the board's own margin; it imports this module

    plain = held("US", fund)
    traded = {bar.day: bar for bar in _kept(path, plain)}
    whole = _kept(path, replace(plain, symbol=fund + TAG, adjusted=True))
    if not traded or not whole:
        lacked = "as traded" if not traded else "with dividends in"
        return f"opens {fund}: could not tell, no daily bars are held {lacked}"
    judged = [(bar.day, _false_open(bar, traded.get(bar.day), OPENS_AGREE)) for bar in whole]
    said = "; ".join(
        f"{words} on {', '.join(days)}"
        for words, verdict in (
            ("false opening price", True),
            ("no traded open, so could not tell", None),
        )
        if (days := [str(day) for day, false in judged if false is verdict])
    )
    sound = f"no false opening price in {len(whole)} days, {whole[0].day} to {whole[-1].day}"
    return f"opens {fund}: {said or sound}"


def main(args: Sequence[str], data: Path) -> str:
    """`shiller`, `monthend`, `monthprice`, `bills` or `index <table.csv>`: the table let into
    the store under data, then read back from it; one line saying the rows added and held, the
    first and the last. `opens <FUND>` instead reads only (see opens)."""
    if len(args) == 2 and args[0] == "opens":
        return opens(data / bars.LIVE, args[1])
    lines: dict[str, tuple[Callable[[Path, str], int], Line, str]] = {
        name: (partial(_months, line, source, read), line, "months")
        for name, line, source, read in (
            ("shiller", shiller.LINE, Source.SHILLER, shiller.total_return),
            ("monthend", shiller.MONTH_END_LINE, Source.ARCHIVE, shiller.month_end),
            ("monthprice", shiller.MONTH_END_PRICE_LINE, Source.ARCHIVE, shiller.month_end_price),
        )
    } | {
        "bills": (enter_bills, bills.RATE_LINE, "months"),
        "index": (enter_index, SPX_LINE, "days"),
    }
    if len(args) != 2 or args[0] not in lines:
        raise ValueError(
            "universe_history: shiller <table.csv> | monthend <table.csv> | monthprice"
            " <table.csv> | bills <table.csv> | index <table.csv> | opens <FUND>"
        )
    enter, line, unit = lines[args[0]]
    path = data / bars.LIVE
    table = Path(args[1]).read_text(encoding="utf-8")  # bounded: a table of rows
    added = enter(path, table)
    held = bars.daily(path, line)
    return f"{line.symbol}: {added} {unit} added, {len(held)} held, {held[0].day} to {held[-1].day}"


def missing(path: Path, line: Line, until: date) -> tuple[date, ...]:
    """The sessions from the line's first bar to before `until` that the database holds no bar
    for; none for a line it holds nothing of."""
    held = _held(path, line)
    if not held:
        return ()
    return tuple(
        d for d in venues.sessions(line.venue, min(held), until - timedelta(1)) if d not in held
    )


def astray(path: Path, line: Line, day: date) -> tuple[date, ...]:
    """The days the line holds a close the store's own judgement finds in another unit (dollars or
    pence among pounds); none for a line it holds nothing of. No bar is changed."""
    held = bars.daily(path, line) if _held(path, line) else ()
    _, faults, _ = store.judge(line, held, day, keeper_round.pound_closes(path))
    return tuple(sorted({f.day for f in faults if ASTRAY in f.what} & {b.day for b in held}))


def run(path: Path, named: Iterable[Line], day: date, london: Iterable[Line] = ()) -> str:
    """One line naming, for the named lines (the yardsticks), the sessions missing before day,
    and for each London line, the days its close is in another unit."""
    gaps = "".join(
        f"; {line.symbol} has no bar on {', '.join(map(str, lost))}"
        for line in named
        if (lost := missing(path, line, day))
    )
    units = "".join(
        f"; {line.symbol} has a close in another unit on {', '.join(map(str, odd))}"
        for line in london
        if line.venue == "LSE" and (odd := astray(path, line, day))
    )
    return f"research history{gaps}{units}"


if __name__ == "__main__":
    DATA = os.environ.get("KESTREL2_DATA") or sys.exit("universe_history: no KESTREL2_DATA")
    sys.stdout.write(main(sys.argv[1:], Path(DATA)) + chr(10))
