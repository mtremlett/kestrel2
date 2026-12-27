"""trend - THE TREND AND MARKET FILTERS ON A NEW BUY (his 26 Nov, R-RUNNER-544): no buy in a line
whose last close is under its own 200-day average, nor while its venue's index line is under its
own. A line or index with under 200 closes cannot be judged and does not refuse. Sales never
pass here, nor the five daily strategies' buys, whose published rules name no such filter (his
18 Dec: "The index filter is the desk's own addition too"; day_send.rule_refusal)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from decimal import Decimal

from desk.halt import Blocker
from desk.lines import Line
from desk.store import Bar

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


def weather(bars: Mapping[str, Sequence[Bar]]) -> str:
    """The day's regime in one line, as the buy filter reads it: each venue's index over or under
    its 200-day average, or not judged when the day was not handed it or it has too few closes."""
    said = []
    for venue, index in INDEX.items():
        if len(bars.get(index, ())) < TREND_SESSIONS:
            said.append(f"{index} not judged ({venue})")
        else:
            side = "under" if _under(bars[index]) else "over"
            said.append(f"{index} {side} its 200-day average ({venue})")
    return "Market weather: " + "; ".join(said)
