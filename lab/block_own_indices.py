"""block_own_indices - the old house code's stochastic RSI and money flow index, each worked out as
its page writes it (g610, g614), main's own two differing where a window has no fall and in how
the first days are averaged. Each fires on the day its index falls under `level` (a buy) and on
any day it stands over `level` (a sell), as `lab.block_own_falls.Fall` does; both run from the
first bar shown."""

from __future__ import annotations

from collections import deque
from decimal import Decimal
from functools import partial

from desk.store import Bar
from desk.strategy import ZERO
from lab.block_base import DAYS_RANGE, Kind, Param, Spot
from lab.block_own_falls import Fall

_HALF, _FIFTY = Decimal("0.5"), Decimal(50)


class HouseStochRsi(Fall):
    """The `n`-day RSI, its average gain and loss started at the first day's change and moved a
    `n`-th of the gap a day, 50 while there has been no loss; then its place between the lowest
    and highest of its own last `n` readings, today in, a half when they are all equal."""

    def __init__(self, n: int, pct: int, over: bool = False) -> None:
        level = Decimal(pct) / 100
        super().__init__(None if over else level, level)
        self._n = n
        self._last: Decimal | None = None
        self._gain: Decimal | None = None
        self._loss = ZERO
        self._rsis: deque[Decimal] = deque(maxlen=n)

    def _rsi(self, close: Decimal) -> Decimal:
        """The RSI with this close in."""
        if self._last is not None:
            change = close - self._last
            up, down = max(change, ZERO), max(-change, ZERO)
            if self._gain is None:
                self._gain, self._loss = up, down
            else:
                self._gain += (up - self._gain) / self._n
                self._loss += (down - self._loss) / self._n
        self._last = close
        if not self._loss or self._gain is None:
            return _FIFTY
        return 100 - 100 / (1 + self._gain / self._loss)

    def _read(self, bar: Bar) -> Decimal:
        """The stochastic RSI with this bar in."""
        self._rsis.append(self._rsi(bar.close))
        low, high = min(self._rsis), max(self._rsis)
        return (self._rsis[-1] - low) / (high - low) if high > low else _HALF


class HouseMoneyFlow(Fall):
    """The `n`-day money flow index on high, low and close over three: the flow of the days that
    price rose against that of the days it fell, unchanged days neither; 50 when none fell."""

    def __init__(self, n: int, level: int, over: bool = False) -> None:
        super().__init__(None if over else Decimal(level), Decimal(level))
        self._typical: Decimal | None = None
        self._flows: deque[tuple[Decimal, Decimal]] = deque(maxlen=n)

    def _read(self, bar: Bar) -> Decimal:
        """The index with this bar in."""
        typical = (bar.high + bar.low + bar.close) / 3
        flow = typical * bar.volume
        was, self._typical = self._typical, typical
        rose, fell = was is not None and typical > was, was is not None and typical < was
        self._flows.append((flow if rose else ZERO, flow if fell else ZERO))
        up, down = (sum(side, ZERO) for side in zip(*self._flows, strict=True))
        return 100 - 100 / (1 + up / down) if down else _FIFTY


_HUNDREDTHS = Param(int, 1, 99)
INDEX_BLOCKS = {
    "house_stoch_rsi_falls_under": Spot(
        Kind.ENTRY, HouseStochRsi, {"n": DAYS_RANGE, "pct": _HUNDREDTHS}
    ),
    "house_stoch_rsi_over": Spot(
        Kind.EXIT, partial(HouseStochRsi, over=True), {"n": DAYS_RANGE, "pct": _HUNDREDTHS}
    ),
    "house_money_flow_falls_under": Spot(
        Kind.ENTRY, HouseMoneyFlow, {"n": DAYS_RANGE, "level": _HUNDREDTHS}
    ),
    "house_money_flow_over": Spot(
        Kind.EXIT, partial(HouseMoneyFlow, over=True), {"n": DAYS_RANGE, "level": _HUNDREDTHS}
    ),
}
