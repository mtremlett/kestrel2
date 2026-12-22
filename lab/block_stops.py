"""block_stops - his three stops (the operator's backtest spec, 29 Nov) as blocks, each walked
with the position as `lab.blocks.TrailingStop` is: set on the first bar seen held from the bar
the position was bought on (the last bar seen out), forgotten when the position is out, and
firing on a close at or under its level. A stop not fed enough bars by the buy does not fire
for that position.

`fixed_stop`: the buying close less `pct` per cent, never moved (his 3).
`support_trail`: the lowest low of the `n` bars before less `pct` per cent, raised as that
floor rises and never lowered (his 5 and 0.5).
`atr_ratchet`: the buying close less `k` times Wilder's `n`-bar average true range then, raised
by `step` times that range each time the close gains another `step` of it (his 14, 2 and 1).

A fourth is a card's own (T4-33): `stop_from_paid`, the open bought at less `k` plain mean ranges.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping
from decimal import ROUND_HALF_UP, Decimal

from desk.store import Bar
from desk.strategy import _Wilder
from lab.block_base import DAYS_RANGE, Block, Kind, Param, Spot


class _Walked(Block):
    """A stop's level walked with the position: `start` sets it from the buying bar, `walk`
    may raise it on each held bar; it fires on a close at or under the level."""

    def __init__(self) -> None:
        self._bought: Bar | None = None  #: the last bar seen out: the one bought on, if held now
        self._level: Decimal | None = None

    def start(self, bought: Bar) -> Decimal | None:
        """The level on the first held bar, from the bar bought on; None while unknown."""
        raise NotImplementedError

    def walk(self, bar: Bar, level: Decimal) -> Decimal:  # noqa: ARG002 - moves a trailing one
        """The level after a held bar; by default it never moves."""
        return level

    def take(self, bar: Bar) -> None:
        """Takes in every bar after it is judged, held or not."""

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        if not holding:
            self._level, self._bought = None, bar
        elif self._level is None and self._bought is not None:
            self._level = self.start(self._bought)
            self._bought = None
        fires = False
        if holding and self._level is not None:
            self._level = self.walk(bar, self._level)
            fires = bar.close <= self._level
        self.take(bar)
        return fires


class FixedStop(_Walked):
    """Fires on a close at or under the buying close less `pct` per cent."""

    def __init__(self, pct: Decimal) -> None:
        super().__init__()
        self._keep = 1 - Decimal(pct) / 100

    def start(self, bought: Bar) -> Decimal | None:
        """The buying close less the per cent."""
        return bought.close * self._keep


class SupportTrail(_Walked):
    """Fires on a close at or under the lowest low of the `n` bars before it less `pct` per
    cent, the level raised with that floor and never lowered while held."""

    def __init__(self, n: int, pct: Decimal) -> None:
        super().__init__()
        self._lows: deque[Decimal] = deque(maxlen=n)
        self._keep = 1 - Decimal(pct) / 100

    def _floor(self) -> Decimal | None:
        full = len(self._lows) == self._lows.maxlen
        return min(self._lows) * self._keep if full else None

    def start(self, bought: Bar) -> Decimal | None:  # noqa: ARG002 - the floor is the window's
        """The floor of the `n` bars before the first held bar, less the per cent."""
        return self._floor()

    def walk(self, bar: Bar, level: Decimal) -> Decimal:  # noqa: ARG002 - judged on the bars before
        """The higher of the level and the floor of the `n` bars before this one."""
        floor = self._floor()
        return level if floor is None else max(level, floor)

    def take(self, bar: Bar) -> None:
        """Takes in the bar's low."""
        self._lows.append(bar.low)


class AtrRatchet(_Walked):
    """Fires on a close at or under the buying close less `k` times the `n`-bar ATR then; the
    stop steps up by `step` ATRs each time the close reaches another `step` ATRs over the
    buying close. That ATR is the one known at the buy, to four places, fixed for the position."""

    def __init__(self, n: int, k: Decimal, step: Decimal) -> None:
        super().__init__()
        self._ranges, self._k, self._step = _Wilder(n), Decimal(k), Decimal(step)
        self._last: Decimal | None = None  #: the close before, for the true range
        self._atr = self._next = Decimal(0)

    def start(self, bought: Bar) -> Decimal | None:
        """The buying close less k ATRs; the first step lies `step` ATRs over that close."""
        if self._ranges.value is None:
            return None
        self._atr = self._ranges.value.quantize(_PLACE, rounding=ROUND_HALF_UP)
        self._next = bought.close + self._step * self._atr
        return bought.close - self._k * self._atr

    def walk(self, bar: Bar, level: Decimal) -> Decimal:
        """The level stepped up once for each step the close has reached, counted at once; a
        flat line (an ATR under a ten-thousandth, so 0) has no steps: its stop stays put."""
        stride = self._step * self._atr
        if stride <= 0 or bar.close < self._next:
            return level
        steps = (bar.close - self._next) // stride + 1
        self._next += steps * stride
        return level + steps * stride

    def take(self, bar: Bar) -> None:
        """Takes in the bar's true range."""
        last, self._last = self._last, bar.close
        if last is not None:
            self._ranges.add(max(bar.high, last) - min(bar.low, last))


class StopFromPaid(Block):
    """Fires on a close UNDER the price paid, the open of the first bar held, less `k` times the
    plain mean of the `n` true ranges known at the close before it; never moved. Nothing is bought
    before those `n` are known (`ready`). Only for a rule filled at the next open."""

    def __init__(self, n: int, k: Decimal) -> None:
        self._ranges: deque[Decimal] = deque(maxlen=n)
        self._k, self._held = Decimal(k), False
        self._last: Decimal | None = None  #: the close before, for the true range
        self._level: Decimal | None = None

    @property
    def ready(self) -> bool:
        """Whether every range a buy's stop is set by is known."""
        return len(self._ranges) == self._ranges.maxlen

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        if holding and not self._held:
            n = self._ranges.maxlen or 0
            self._level = bar.open - self._k * sum(self._ranges) / n if self.ready else None
        self._held = holding
        if self._last is not None:
            self._ranges.append(max(bar.high, self._last) - min(bar.low, self._last))
        self._last = bar.close
        return holding and self._level is not None and bar.close < self._level


_PLACE = Decimal("0.0001")  #: the ATR fixed at the buy to a price's places: a decayed one is 0
#: 0 is the support itself, or a ratchet that never steps: each still a question. A stop's width
#: from the buying close is at least a tenth: 0 sells on the first flat close, asking nothing.
_BELOW, _ATRS = Param(Decimal, 0, 50), Param(Decimal, 0, 10)
_WIDE, _KS = Param(Decimal, Decimal("0.1"), 50), Param(Decimal, Decimal("0.1"), 10)
#: His three stops and the card's by name, with their parameters' ranges, for `lab.blocks.BLOCKS`.
WALKED_STOPS: Mapping[str, Spot] = {
    "fixed_stop": Spot(Kind.STOP, FixedStop, {"pct": _WIDE}),
    "support_trail": Spot(Kind.STOP, SupportTrail, {"n": DAYS_RANGE, "pct": _BELOW}),
    "atr_ratchet": Spot(Kind.STOP, AtrRatchet, {"n": DAYS_RANGE, "k": _KS, "step": _ATRS}),
    "stop_from_paid": Spot(Kind.STOP, StopFromPaid, {"n": DAYS_RANGE, "k": _KS}),
}
