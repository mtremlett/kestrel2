"""trend - THE TREND AND MARKET FILTERS on a new buy (his 26 Nov, R-RUNNER-544): none in a line
whose last close is under its own 200-day average, none while its venue's index line is under
its own. A line with fewer than WINDOW closes has no average to be under: the rule cannot say."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from decimal import Decimal

from desk.lines import Line
from desk.store import Bar

WINDOW = 200
INDEX = {"LSE": "ISF", "US": "SPY"}  #: each venue's index line: the FTSE 100, the S&P 500


def under(bars: Sequence[Bar]) -> bool:
    """Whether the last close is under the average of the last WINDOW closes."""
    if len(bars) < WINDOW:
        return False
    return bars[-1].close < sum((b.close for b in bars[-WINDOW:]), start=Decimal(0)) / WINDOW


def index_bars(archive: Mapping[Line, Sequence[Bar]], venue: str) -> Sequence[Bar]:
    """The bars of the venue's index line, read from the archive; none if it holds none."""
    return next((b for ln, b in archive.items() if ln.symbol == INDEX[venue]), ())


def refused(line: Line, bars: Sequence[Bar], index: Sequence[Bar]) -> str | None:
    """Why a buy in the line is refused on trend or market, in words; None if neither."""
    if under(bars):
        return f"{line.symbol} closed under its {WINDOW}-day average"
    if under(index):
        return f"{INDEX[line.venue]}, the {line.venue} index, is under its {WINDOW}-day average"
    return None
