"""block_own_channel - a regression channel's zone, from Petra Volkova's printed code (The
Financial Hacker, 9 April 2025): a least-squares line is fitted to the last `n` closes, x being
0 at the oldest and n - 1 today. For i from n down to 1 the close i bars ago is set against the
line at n - i, so today's close is left out and the one before the fit is in: the highest
distance, never under nothing, is HighDev; the lowest, never over nothing, LowDev. The zone is
`pct` hundredths of HighDev plus LowDev, signs kept, as she kept it, though it can lie outside
the bands. A close under today's line plus LowDev plus the zone is a buy; one over today's line
plus HighDev less the zone a sell. The buy is silent on the first `wait` bars, and both until n + 1
closes are seen; the sell has no wait, as it counts only once held, after the buy's. Exact
fractions throughout, never rounded."""

from __future__ import annotations

from collections import deque
from fractions import Fraction

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Param, Spot


class CloseInChannelZone(Block):
    """Fires on a close in the low zone of the `n`-day channel (a buy) or its high zone."""

    def __init__(self, n: int, pct: int, wait: int, high: bool) -> None:
        self._closes: deque[Fraction] = deque(maxlen=n + 1)
        self._n, self._share, self._wait, self._high = n, Fraction(pct, 100), wait, high
        self._seen = 0

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        self._closes.append(Fraction(bar.close))
        self._seen += 1
        n = self._n
        if self._seen <= self._wait or len(self._closes) <= n:
            return False
        fit = list(self._closes)[1:]
        mid_x, mid_y = Fraction(n - 1, 2), sum(fit) / n
        slope = sum((x - mid_x) * (y - mid_y) for x, y in enumerate(fit)) / sum(
            (x - mid_x) ** 2 for x in range(n)
        )
        gaps = [self._closes[n - i] - mid_y - slope * (n - i - mid_x) for i in range(n, 0, -1)]
        high_dev, low_dev = max(0, *gaps), min(0, *gaps)
        zone, close, today = (
            self._share * (high_dev + low_dev),
            self._closes[-1],
            mid_y + slope * (n - 1 - mid_x),
        )
        if self._high:
            return close > today + high_dev - zone
        return close < today + low_dev + zone


def _low(n: int, pct: int, wait: int) -> CloseInChannelZone:
    """The buy: a close in the channel's low zone."""
    return CloseInChannelZone(n, pct, wait, high=False)


def _high(n: int, pct: int) -> CloseInChannelZone:
    """The sell: a close in the channel's high zone, from its first full channel."""
    return CloseInChannelZone(n, pct, 0, high=True)


_ZONE, _WAIT = Param(int, 1, 50), Param(int, 0, 400)
CHANNEL_BLOCKS = {
    "close_in_channel_low_zone": Spot(
        Kind.ENTRY, _low, {"n": DAYS_RANGE, "pct": _ZONE, "wait": _WAIT}
    ),
    "close_in_channel_high_zone": Spot(Kind.EXIT, _high, {"n": DAYS_RANGE, "pct": _ZONE}),
}
