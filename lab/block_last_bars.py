"""block_last_bars - the one piece that keeps a strategy's last bars: silent until they are full,
then it asks the one question the strategy's own file gives it, of those bars and its numbers."""

from __future__ import annotations

from collections import deque
from collections.abc import Callable

from desk.store import Bar
from lab.block_base import Block


class LastBars(Block):
    """Fires when `ask` says so of the last bars, as many as the number named `days`."""

    def __init__(self, ask: Callable[..., bool], days: str, **numbers: int) -> None:
        self._bars: deque[Bar] = deque(maxlen=numbers[days])
        self._ask, self._numbers = ask, numbers

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        self._bars.append(bar)
        full = len(self._bars) == self._bars.maxlen
        return full and self._ask(list(self._bars), **self._numbers)
