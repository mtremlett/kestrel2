"""block_own_average_run - g1518's VIX timing in our form: a set number of closes in a row on one
side of their own plain mean, today's in. A close on the mean, or on the other side of it, starts
the count again, and none is counted until `n` closes are seen. The calm parts buy after `run`
closes under the mean and sell after as many over it; the fear parts the other way about. Exact
decimals, never rounded."""

from __future__ import annotations

from collections import deque
from decimal import Decimal
from functools import partial

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot


class AverageRun(Block):
    """Fires while the last `run` closes each stood over their mean of `n`, or, not `over`,
    under it."""

    def __init__(self, n: int, run: int, over: bool) -> None:
        self._closes: deque[Decimal] = deque(maxlen=n)
        self._run, self._over, self._count = run, over, 0

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        self._closes.append(bar.close)
        n = self._closes.maxlen or 0
        if len(self._closes) < n:
            return False
        gap = bar.close * n - sum(self._closes)  #: against the mean, with nothing divided
        self._count = self._count + 1 if (gap > 0 if self._over else gap < 0) else 0
        return self._count >= self._run


_RUN_LENGTHS = {"n": DAYS_RANGE, "run": DAYS_RANGE}
AVERAGE_RUN_BLOCKS = {
    name: Spot(kind, partial(AverageRun, over=over), _RUN_LENGTHS)
    for name, kind, over in (
        ("vix_calm_run", Kind.ENTRY, False),
        ("vix_fear_run", Kind.ENTRY, True),
        ("vix_calm_over", Kind.EXIT, True),
        ("vix_fear_over", Kind.EXIT, False),
    )
}
