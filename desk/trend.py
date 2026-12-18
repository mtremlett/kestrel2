"""trend - THE TREND AND MARKET FILTERS ON A NEW BUY (his 26 Nov, R-RUNNER-544): no buy in a line
whose last close is under its own 200-day average, nor while its venue's index line is under its
own. The five (desk.strategy.STRATEGIES) are held to no index, and to their own line's average
only where their rule says so. A line or index with under 200 closes cannot be judged and does
not refuse. Sales never pass here."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from decimal import Decimal

from desk.halt import Blocker
from desk.lines import Line
from desk.store import Bar
from desk.strategy import STRATEGIES

#: the five whose published rule names the line's own 200-day filter (his 18 Dec, RB-199)
OWN_AVERAGE = frozenset({"rsi2_pullback", "bollinger_pullback"})

TREND_SESSIONS = 200  #: sessions in the average
INDEX = {"LSE": "ISF", "US": "SPY"}  #: each venue's index line, read from the one price door


def by_symbol(
    archive: Mapping[Line, Sequence[Bar]], market: Mapping[str, Sequence[Bar]] | None = None
) -> dict[str, Sequence[Bar]]:
    """The bars a refusal reads, by symbol: the archive's, over the index bars a round made again
    hands beside the lines it trades (market), the one home of the lookup for every buyer."""
    return {**(market or {}), **{line.symbol: bars for line, bars in archive.items()}}


def _under(bars: Sequence[Bar]) -> bool:
    """Whether the last close is under the mean of the last sessions; False if too young."""
    if len(bars) < TREND_SESSIONS:
        return False
    closes = [Decimal(b.close) for b in bars[-TREND_SESSIONS:]]
    return closes[-1] < sum(closes) / TREND_SESSIONS


def refusal(
    name: str, line: Line, bars: Sequence[Bar], archive: Mapping[str, Sequence[Bar]]
) -> tuple[str, Blocker] | None:
    """Why the buy of line is refused, with its blocker, or None. archive: bars by symbol."""
    index = INDEX[line.venue]
    parts = name.split("-")
    strategy = parts[1] if len(parts) >= 3 else ""
    if strategy in STRATEGIES:  #: the five: no index filter; a line's own only where theirs
        if strategy in OWN_AVERAGE and _under(bars):
            return f"{name}: not sent, {line.symbol} closed under its 200-day average", Blocker.GATE
        return None
    if _under(bars):
        return f"{name}: not sent, {line.symbol} closed under its 200-day average", Blocker.GATE
    if archive.get(index) == ():  #: a round that left its index out hands it empty, by name
        return (
            f"{name}: not sent, {index}, the {line.venue} index line, has no fresh bars",
            Blocker.GATE,
        )
    if _under(archive.get(index, ())):
        words = f"{index}, the {line.venue} index line, closed under its 200-day average"
        return f"{name}: not sent, {words}", Blocker.GATE
    return None
