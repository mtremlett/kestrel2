"""universe_parts - how research reads the list's bars, split from lab/universe.py: its rule for
the large moves nobody has confirmed (the store parks a ticker for one and that is not loosened;
the desk cannot import this module, so the rule can decide no trade), the longest run on one
scale of price, and the second source of London's daily bars."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from statistics import median

import numpy as np

from desk import bars as database
from desk import store, venues
from desk.lines import Line
from desk.store import Bar

#: The one window: from where the daily history is carried back to, to the last session
#: before the set first ran. A later end is a new set of trials, on purpose.
START, END = date(2000, 1, 1), date(2026, 11, 13)
VAULT = timedelta(days=365)  #: the last year before the window's end, sealed from every judging run
SEALED_TO = END - VAULT  #: the last day a sealed door gives: one date for every line

#: Research's rule for a move the store parks for (docs/DECISIONS.md, the data lane's). Read
#: on the list's 406 such moves of 13 November 2026: a fall made wholly between two sessions
#: on under this many times the usual value traded looks each time like a change of scale (a
#: split the archive did not adjust, a demerger, a special payment: fifteen, the heaviest on
#: 2.3 times, none confirmed from a second source); the lightest real fall came on 2.8. Two
#: that look like changes of scale, on 2.5 and 4.4 times, are read as losses. The usual is
#: the median of the USUAL sessions before. The number was chosen looking at that one list.
HEAVY, USUAL = Decimal("2.5"), 20


def due(first: date, last: date) -> tuple[date, ...]:
    """New York's sessions a history from `first` owes: to the seal, or its `last` where later."""
    return venues.sessions("US", first, max(last, SEALED_TO))


@dataclass(frozen=True)
class History:
    """A ticker's bars as research reads them: its longest run on one scale of price. It
    stops short of the store's last day when a day of `rescaled` is later than its last bar:
    it is then no guide to today. Which run is longest can change as sessions gather."""

    bars: tuple[Bar, ...]  #: oldest first, none either side of a change of scale
    #: The days among them of an unconfirmed move, read as the market's. One made within a
    #: day is named on that day and on the next, whose bar sits far from where the day began.
    moves: tuple[date, ...]
    rescaled: tuple[date, ...]  #: every change of scale in what the store keeps for it


def _rescaled(before: Sequence[Bar], bar: Bar) -> bool:
    """An unconfirmed move is a change of the price's scale, not a move a holder lived
    through, when it was made wholly between two sessions and it is a rise, or a fall on
    ordinary trading. A rise is never believed unconfirmed: the desk only buys, so counting
    a false windfall flatters a study and disbelieving a real one cannot. A fall is
    disbelieved only on trading under HEAVY times a usual that is known: forgetting a real
    loss flatters every strategy, so a fall with no usual volume to judge it by is believed.
    The price of disbelief is the bars on the shorter side of the move, which go unread."""
    last = before[-1].close
    usual = median(b.close * b.volume for b in before[-USUAL:])
    quiet = bar.close * bar.volume < HEAVY * usual
    return bar.low > last * store.JUMP or (bar.high * store.JUMP < last and quiet)


def read(path: Path, line: Line) -> History:
    """A ticker's bars from the history database beside the live file at path, the one door
    for prices: a bar held only in a CSV file is never read. Else as `_history`. A line the
    database holds no bar for raises FileNotFoundError naming it, as a missing file did: a
    cell left unjudged and counted (`ladder.FAILED`), never a stopped run."""
    try:
        held = database.daily(path, line)
    except LookupError:  # never held: told as no bar, below
        held = ()
    if not held:
        raise FileNotFoundError(f"{line.symbol} on {line.venue}: the history database holds no bar")
    return _history(held, line)


def _history(bars: tuple[Bar, ...], line: Line) -> History:
    """The longest run of bars on one scale. No trade is priced
    across a change of scale: the bars are the longest run between two (the later of two as
    long), and the unconfirmed moves inside it are named, so that a verdict can say how many
    it was held through."""
    at = {bar.day: n for n, bar in enumerate(bars)}
    moved = [at[day] for day in store.moves(line, bars)]
    cuts = [n for n in moved if _rescaled(bars[:n], bars[n])]
    edges = [0, *cuts, len(bars)]
    start, end = max(zip(edges, edges[1:], strict=False), key=lambda run: (run[1] - run[0], run))
    listed = tuple(bars[n].day for n in moved if start < n < end)
    return History(bars[start:end], listed, tuple(bars[n].day for n in cuts))


def matrix(folder: Path) -> Callable[[Line, date], tuple[Bar, ...]]:
    """The second source: the old desk's Stooq daily matrices in folder, read only. It knows
    London lines only, in pence; a line it holds no file for has no bars from it."""

    def second(line: Line, day: date) -> tuple[Bar, ...]:
        stem = folder / f"{line.symbol}.UK_1d"
        if line.venue != "LSE" or not stem.with_name(stem.name + "_ts.npy").is_file():
            return ()
        rows = np.load(stem.with_name(stem.name + "_ohlcv.npy"))
        stamps = np.load(stem.with_name(stem.name + "_ts.npy"))
        bars = []
        for n, stamp in enumerate(stamps):
            when = datetime.fromtimestamp(int(stamp) / 1000, UTC).date()
            o, h, lo, c = (Decimal(str(round(float(rows[k, n]), 3))) / 100 for k in range(4))
            if when < day:
                bars.append(Bar(when, o, h, lo, c, int(rows[4, n])))
        return tuple(bars)

    return second


def breadth(path: Path, lines: Sequence[Line]) -> dict[date, tuple[int, int]]:
    """Each session's advances and declines among the lines (R-RUNNER-346): a line advances
    when its close is above its previous bar's, declines when below, and is left out when
    unchanged or first. Read through `read`, the history database at path, so no change of
    scale counts as a move; a line it holds no bar for is left out. Counts only: a day's ratio
    is the caller's."""
    tally: dict[date, list[int]] = {}
    for line in lines:
        try:
            held = read(path, line).bars
        except FileNotFoundError:
            continue
        for before, bar in zip(held, held[1:], strict=False):
            if bar.close != before.close:
                tally.setdefault(bar.day, [0, 0])[bar.close < before.close] += 1
    return {day: (up, down) for day, (up, down) in sorted(tally.items())}


#: Ten kinds of asset: the US fund of the longest history, the London fund a UK account may buy.
BROAD = {
    "US shares": ("VTI", "VUSA"),
    "other developed shares": ("EFA", "XMWX"),
    "emerging shares": ("EEM", "EIMI"),
    "UK shares": ("EWU", "ISF"),
    "long US Treasuries": ("TLT", "IDTL"),
    "medium US Treasuries": ("IEF", "CBU7"),
    "gold": ("GLD", "SGLN"),
    "commodities": ("DBC", "CMOD"),
    "property": ("IYR", "IWDP"),
    "cash": ("SHY", "ERNS"),
}
AGREE, YEARS = 0.95, 2  #: below AGREE the London fund does not stand for its US one


@dataclass(frozen=True)
class Stand:
    """One kind's two funds: first days, holes, and the monthly returns' agreement in pounds."""

    kind: str
    first: tuple[date, date]  #: the US fund's, then the London fund's
    holes: tuple[int, int]
    agree: float | None

    def says(self) -> str:
        """The line the command prints."""
        shown = "too few months" if self.agree is None else f"{self.agree:.3f}"
        word = "stands" if self.agree is not None and self.agree >= AGREE else "DOES NOT STAND"
        first, holes = " / ".join(map(str, self.first)), " / ".join(map(str, self.holes))
        return f"{self.kind}: first {first}, holes {holes}, agree {shown} {word}"


def _returns(held: Sequence[Bar], pounds: Mapping[date, Decimal] | None) -> dict[int, float]:
    """Monthly returns (key year * 12 + month) on last closes, in pounds given rates."""
    last = {bar.day.year * 12 + bar.day.month: bar for bar in held}
    ends = {
        m: float(bar.close * (1 if pounds is None else pounds[bar.day]))
        for m, bar in last.items()
        if pounds is None or bar.day in pounds
    }
    return {m: ends[m] / ends[m - 1] - 1 for m in ends if m - 1 in ends and ends[m - 1] > 0}


def stand(
    path: Path,
    day: date,
    rates: Mapping[date, Decimal],
    listed: Mapping[tuple[str, str], Line],
    missing: Callable[[Path, Line, date], Sequence[date]],
) -> tuple[Stand, ...]:
    """Each kind's standing from the history database at path, holes counted by `missing` (given,
    so this module never reaches the ladder); a kind short of a held fund raises LookupError."""
    if not rates:
        raise LookupError("no rates: the pound table holds none, so no fund is read in pounds")
    found = []
    for kind, (us, london) in BROAD.items():
        lines = [ln for ln in (listed.get((us, "US")), listed.get((london, "LSE"))) if ln]
        held = [database.daily(path, ln) for ln in lines]
        if len(lines) < 2 or not all(held):
            raise LookupError(f"{kind}: {us} or {london} is not held on the research list")
        mine = _returns(held[0], rates)
        theirs = _returns(held[1], rates if lines[1].currency == "USD" else None)
        both, agree = sorted(mine.keys() & theirs.keys()), None
        if len(both) >= 12 * YEARS:
            agree = float(np.corrcoef([[mine[m] for m in both], [theirs[m] for m in both]])[0, 1])
        holes = (len(missing(path, lines[0], day)), len(missing(path, lines[1], day)))
        found.append(Stand(kind, (held[0][0].day, held[1][0].day), holes, agree))
    return tuple(found)
