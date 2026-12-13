"""ladder_lev_bars - SET LEV'S BARS: a leveraged fund's history modelled from its index fund back to
the index's first bar (`lab/leveraged.py`), so a rule meets 2000 and 2008 though the real fund
starts in 2010. Its days before the real fund's first are modelled, the real bars standing from
there; the model stands only where it grows within a point a year of the real fund, else the real
bars stand and the refusal's words come back. A modelled day carries its own open, high and
low, so a stop there is met as on a real day. A modelled line is never one the desk can buy."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from desk.lines import Line
from desk.store import Bar
from lab import bills, history_bars, leveraged, universe
from lab.batch import Bars
from lab.leveraged import Day

#: Each 2x or 3x line of the research list and the index fund it follows: (symbol, index, multiple).
MODELLED = (
    ("QLD", "QQQ", 2),
    ("SSO", "SPY", 2),
    ("TQQQ", "QQQ", 3),
    ("UPRO", "SPY", 3),
    ("SPXL", "SPY", 3),
)
FEE, SPREAD = Decimal("0.0095"), Decimal("0.005")  #: a year's fee and borrowing spread
STOP_WORDS = (
    "a modelled day carries its own open, high and low: a stop there is met as on a real day"
)


def served(read: Bars, line: Line) -> tuple[Sequence[Bar], str]:
    """The line's bars and what is to be said of them: its own bars and "" for a line outside
    `MODELLED`; the modelled bars and "modelled from <day>" where the model holds; its own bars and
    the refusal's words where it does not."""
    row = next((r for r in MODELLED if r[0] == line.symbol), None)
    own = read(line)
    if row is None:
        return own, ""
    by_symbol = {one.symbol: one for one in universe.UNIVERSE}
    try:
        index = [Day(b.day, b.open, b.high, b.low, b.close) for b in read(by_symbol[row[1]])]
        months = [bills.Month(bar.day, bar.close, "") for bar in read(bills.RATE_LINE)]
        fund = leveraged.model(index, months, row[2], FEE, SPREAD)
        fund = leveraged.checked(fund, [(bar.day, bar.close) for bar in own])
    except ValueError as refused:
        return own, f"{line.symbol} on its own history: {refused}"
    join = {d.day: d.close for d in fund.days}.get(own[0].day)
    if join is None:
        return own, f"{line.symbol} on its own history: the model has no close on {own[0].day}"
    scale = own[0].close / join  #: the modelled days carried to meet the real fund's first close
    before = tuple(
        Bar(d.day, d.open * scale, d.high * scale, d.low * scale, d.close * scale, 0)
        for d in fund.days
        if d.day < own[0].day
    )
    return (
        *before,
        *own,
    ), f"{line.symbol} modelled to {own[0].day}, then its own ({fund.name} of {row[1]})"


def reader(home: Path, read: Callable[[Path], Bars] | None = None) -> Bars:
    """`history_bars.reader`'s door, a leveraged line's bars modelled where the model holds."""
    door = (read or history_bars.reader)(home)
    return lru_cache(maxsize=8)(lambda line: served(door, line)[0])


def told(home: Path, lines: Sequence[Line], read: Callable[[Path], Bars] | None = None) -> str:
    """Which of the lines ran on a modelled history and which on their own, in words."""
    door = (read or history_bars.reader)(home)
    said = [words for line in lines if (words := served(door, line)[1])]
    return "; ".join([*said, STOP_WORDS])
