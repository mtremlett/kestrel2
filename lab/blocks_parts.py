"""blocks_parts - the spec book's blocks over a run of day-to-day moves: the big-move stop, and
Clenow's rising score on the desk's own rolling score (`LogSlope`). Kept apart from
`lab.blocks`, which imports them and holds the one list."""

from __future__ import annotations

from collections import deque
from decimal import Decimal

from desk.eponymous_clenow_momentum import RollingScore
from desk.store import Bar
from lab.block_base import Block

LogSlope = RollingScore  #: Clenow's score of the last `n` closes: the desk's own, its one home


class _Moves:
    """The big moves among the last `n` day-to-day changes of the close: a change is big when
    it is more than `pct` per cent of the close before."""

    def __init__(self, n: int, pct: int) -> None:
        self._limit = Decimal(pct) / 100
        self._big: deque[bool] = deque(maxlen=n)
        self._last: Decimal | None = None

    def add(self, close: Decimal) -> bool:
        """Takes in the close; whether a big move lies among the last `n` changes."""
        if self._last is not None:
            self._big.append(abs(close / self._last - 1) > self._limit)
        self._last = close
        return any(self._big)


class RisingScore(Block):
    """Fires when the last `n` closes score above nothing on the desk's rolling Clenow score
    (`LogSlope`, a bar's work fixed whatever `n`) and none of the last `n` changes was a move
    of more than `pct` per cent."""

    def __init__(self, n: int, pct: int) -> None:
        self._slope, self._moves = LogSlope(n), _Moves(n, pct)

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        self._slope.add(bar.close)
        big = self._moves.add(bar.close)
        return self._slope.full and not big and self._slope.score() > 0


class BigMove(Block):
    """Fires while a move of more than `pct` per cent lies among the last `n` changes."""

    def __init__(self, n: int, pct: int) -> None:
        self._moves = _Moves(n, pct)

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        return self._moves.add(bar.close)
