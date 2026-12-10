"""block_months - the spec book's blocks that judge on a month's last close, kept apart from
`lab.blocks` (which has no room), each written once over the desk's own `_Window`."""

from __future__ import annotations

from collections import deque
from decimal import Decimal
from typing import ClassVar

from desk.store import Bar
from desk.strategy import _Window
from lab.block_base import Block


class _MonthEnd(Block):
    """A block judged on each month's first bar, when the bar before is known to be the last
    of its month; it fires when that judgement is its side (`fires_on`)."""

    fires_on: ClassVar[bool]

    def __init__(self) -> None:
        self._previous: Bar | None = None

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        return self.settle(bar) is self.fires_on

    def settle(self, bar: Bar) -> bool | None:
        """Takes in the bar; on a month's first bar, the judgement of the month before's last
        close; None on any other bar."""
        previous = self._previous
        self._previous = bar
        if previous is None or (previous.day.year, previous.day.month) == (
            bar.day.year,
            bar.day.month,
        ):
            return None
        return self.over(previous.close)

    def over(self, close: Decimal) -> bool:
        """Takes in a month's last close: whether it is over the block's mark."""
        raise NotImplementedError(type(self).__name__)


class _OverAverage(_MonthEnd):
    """The last closes of the last `n` months: was the month before over their average (its
    own close included)."""

    def __init__(self, n: int) -> None:
        super().__init__()
        self._ends = _Window(n)

    def over(self, close: Decimal) -> bool:
        """Over the average of the month-end closes, once there are `n` of them."""
        self._ends.add(close)
        return self._ends.full and close > self._ends.mean()


class _OverAgo(_MonthEnd):
    """The last closes of the last `n + 1` months: was the month before over the close `n`
    month-ends earlier."""

    def __init__(self, n: int) -> None:
        super().__init__()
        self._ends: deque[Decimal] = deque(maxlen=n + 1)

    def over(self, close: Decimal) -> bool:
        """Over the month-end `n` before it (False while there are not that many)."""
        self._ends.append(close)
        return len(self._ends) == self._ends.maxlen and self._ends[-1] > self._ends[0]


class MonthEndOverAverage(_OverAverage):
    """Fires on a month's first bar when the month before closed over its `n`-month average."""

    fires_on = True


class MonthEndNotOverAverage(_OverAverage):
    """Fires on a month's first bar when the month before did not close over its average."""

    fires_on = False


class MonthEndOverAgo(_OverAgo):
    """Fires on a month's first bar when the month before closed over the one `n` months earlier."""

    fires_on = True


class MonthEndNotOverAgo(_OverAgo):
    """Fires on a month's first bar when the month before did not close over that of `n` earlier."""

    fires_on = False
