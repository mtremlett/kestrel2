"""block_own_average_cloud - the Ichimoku cloud as Kaufman prints it, drawn from averages: a line
of n days is the average of the highs plus the average of the lows, halved. The first edge is the
mean of the `fast` and `middle` lines, the second the `slow` line, and today's cloud is the one
worked out `ahead` days ago. Green is the first edge over the second, red under; equal edges are no
colour. A buy as the cloud turns green, or as the close moves over both edges of a green cloud; a
sale is the mirror. Whole sums are compared, nothing divided, so equal stays equal."""

from __future__ import annotations

from collections import deque
from decimal import Decimal
from functools import partial

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot


class CloudTurns(Block):
    """Fires on the bar the cloud turns green, or the close moves over it while green; `red`, the
    mirror."""

    def __init__(self, fast: int, middle: int, slow: int, ahead: int, red: bool = False) -> None:
        self._days = fast, middle, slow
        self._sums: deque[Decimal] = deque(maxlen=max(self._days))  #: each day's high plus low
        self._clouds: deque[tuple[Decimal, Decimal]] = deque(maxlen=ahead + 1)
        self._side = -1 if red else 1
        self._colour: int | None = None  #: the colour last had, 0 never yet, None no cloud yet
        self._beyond: bool | None = None  #: whether yesterday's close was past both edges

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        self._sums.append(bar.high + bar.low)
        if len(self._sums) != self._sums.maxlen:
            return False
        sums = list(self._sums)
        a, b, c = self._days
        of_a, of_b, of_c = (sum(sums[-n:], Decimal(0)) for n in self._days)
        # the two edges, each times 4abc
        self._clouds.append(((of_a * b + of_b * a) * c, of_c * 2 * a * b))
        if len(self._clouds) != self._clouds.maxlen:
            return False
        first, second = self._clouds[0]
        colour = (first > second) - (first < second)
        price = bar.close * 4 * a * b * c
        beyond = all(self._side * (price - edge) > 0 for edge in (first, second))
        turned = colour == self._side and self._colour in (0, -self._side)
        moved = colour == self._side and beyond and self._beyond is False
        self._colour = colour or self._colour or 0
        self._beyond = beyond
        return turned or moved


_CLOUD_PARAMS = dict.fromkeys(("fast", "middle", "slow", "ahead"), DAYS_RANGE)

AVERAGE_CLOUD_BLOCKS = {
    name: Spot(kind, make, _CLOUD_PARAMS)
    for name, kind, make in (
        ("ichimoku_cloud_turns_green", Kind.ENTRY, CloudTurns),
        ("ichimoku_cloud_turns_red", Kind.EXIT, partial(CloudTurns, red=True)),
    )
}
