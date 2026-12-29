"""block_own_dip_reclaim - our form of g623's house rule: a buy on a close back over the `days`
and `long`-bar exponential averages, both begun on the first close, the close before under the
`days` one, while an RSI is under `pct`; a sale on a close under either. The RSI begins its gain
and its loss at the first change, moves each one part in `n` a bar, and is 50 while nothing has
fallen."""

from __future__ import annotations

from decimal import Decimal

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Param, Spot
from lab.block_cards import HouseEma


class _Sided(HouseEma):
    """The house average, asked for the other side."""

    def under(self, bar: Bar) -> bool:
        """Takes the bar in; whether it closed under the average, level being neither."""
        return not self.fires(bar) and bar.close != self._ema


class DipReclaimed(Block):
    """Fires on a close over both averages after one under the fast one, the RSI under `pct`."""

    def __init__(self, days: int, long: int, n: int, pct: int) -> None:
        self._over = (HouseEma(days), HouseEma(long))
        self._under = _Sided(days)
        self._n, self._pct, self._dipped = n, pct, False
        self._last: Decimal | None = None
        self._moved: tuple[Decimal, Decimal] | None = None  #: the smoothed gain and loss

    def _calm(self, close: Decimal) -> bool:
        """Whether the RSI, this close in, is under `pct`."""
        last, self._last = self._last, close
        if last is not None:
            gain, loss = max(close - last, Decimal(0)), max(last - close, Decimal(0))
            was_gain, was_loss = self._moved or (gain, loss)
            self._moved = (
                was_gain + (gain - was_gain) / self._n,
                was_loss + (loss - was_loss) / self._n,
            )
        if self._moved is None or not self._moved[1]:
            return self._pct > 50
        gain, loss = self._moved
        return gain * (100 - self._pct) < loss * self._pct

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        del holding
        over = all([average.fires(bar) for average in self._over])  # each takes every bar
        calm = self._calm(bar.close)
        dipped, self._dipped = self._dipped, self._under.under(bar)
        return dipped and over and calm


class UnderEitherEma(Block):
    """Fires on a close under its `days` or its `long`-bar exponential average."""

    def __init__(self, days: int, long: int) -> None:
        self._under = (_Sided(days), _Sided(long))

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        del holding
        return any([average.under(bar) for average in self._under])  # each takes every bar


DIP_RECLAIM_BLOCKS = {
    "house_dip_reclaimed": Spot(
        Kind.ENTRY,
        DipReclaimed,
        {"days": DAYS_RANGE, "long": DAYS_RANGE, "n": DAYS_RANGE, "pct": Param(int, 1, 99)},
    ),
    "close_under_either_house_ema": Spot(
        Kind.EXIT, UnderEitherEma, {"days": DAYS_RANGE, "long": DAYS_RANGE}
    ),
}
