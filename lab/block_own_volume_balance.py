"""block_own_volume_balance - the turn of the average of On-Balance Volume (Kaufman, PDF page
530): the balance adds a day's volume when the close is over yesterday's, takes it away when it is
under, and stands still when they are equal. Its plain average over `days` rises exactly when
today's balance is over that of `days` days before, and falls when it is under, so nothing is
divided. A buy while it rises, a sale while it falls; an average that stands still changes
nothing. Silent until `days` + 1 balances are seen, when two averages are known."""

from __future__ import annotations

from collections import deque
from decimal import Decimal
from functools import partial

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot


class BalanceAverageTurn(Block):
    """Fires on each bar the average of the balance is over yesterday's, or, `down`, under it."""

    def __init__(self, days: int, down: bool = False) -> None:
        self._balances: deque[int] = deque(maxlen=days + 1)
        self._close: Decimal | None = None  #: yesterday's, None before the first bar
        self._down = down

    def see(self, bar: Bar, _holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        before = bar.close if self._close is None else self._close
        last = self._balances[-1] if self._balances else 0
        self._balances.append(last + ((bar.close > before) - (bar.close < before)) * bar.volume)
        self._close = bar.close
        if len(self._balances) != self._balances.maxlen:
            return False
        turn = self._balances[-1] - self._balances[0]
        return turn < 0 if self._down else turn > 0


VOLUME_BALANCE_BLOCKS = {
    name: Spot(kind, make, {"days": DAYS_RANGE})
    for name, kind, make in (
        ("balance_volume_average_rises", Kind.ENTRY, BalanceAverageTurn),
        ("balance_volume_average_falls", Kind.EXIT, partial(BalanceAverageTurn, down=True)),
    )
}
