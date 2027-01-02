"""block_own_woodshedder - Woodshedder's long-term indicator as Kaufman prints it: the change over
`short` days against the change over `long` days, `run` days in a row. Both start from today's
close, so as a difference or as a per cent the short one is the lower exactly when the close
`short` days ago is over the close `long` days ago. Equal is neither side and breaks a run."""

from __future__ import annotations

from collections import deque
from decimal import Decimal
from functools import partial

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot


class ShortChangeRun(Block):
    """Fires while the short change has been under the long one `run` days, or, `over`, over."""

    def __init__(self, short: int, long: int, run: int, over: bool = False) -> None:
        self._closes: deque[Decimal] = deque(maxlen=max(short, long) + 1)
        self._short, self._long, self._need = short, long, run
        self._over = over
        self._run = 0

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        self._closes.append(bar.close)
        if len(self._closes) != self._closes.maxlen:
            return False
        then, base = self._closes[-1 - self._short], self._closes[-1 - self._long]
        #: a higher close `short` days ago makes the short change the lower one
        side = then < base if self._over else then > base
        self._run = self._run + 1 if side else 0
        return self._run >= self._need


WOODSHEDDER_BLOCKS = {
    name: Spot(kind, make, {"short": DAYS_RANGE, "long": DAYS_RANGE, "run": DAYS_RANGE})
    for name, kind, make in (
        ("short_change_under_long_run", Kind.ENTRY, ShortChangeRun),
        ("short_change_over_long_run", Kind.EXIT, partial(ShortChangeRun, over=True)),
    )
}
