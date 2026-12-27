"""blocks - the building blocks a spec is made of, each written once: a small stateful class
shown every bar after its close, answering whether it fires. The indicators are the desk's
own proven parts (`desk.strategy`'s windows, held to the published tables), never copied.

Four kinds: an ENTRY fires when the rule should buy; an EXIT when it should sell; a STOP when
a held position has lost too much; a FILTER allows or forbids a buy. A block compares the bar
with what it saw BEFORE it, then takes it in. One not yet fed enough bars does not fire (a
filter then forbids). No block sizes a trade: the desk's sizer (`desk.orders.size`) does.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Mapping
from decimal import Decimal
from functools import partial
from operator import gt, le, lt

from desk.store import Bar
from desk.strategy import ZERO, _Window
from lab.block_aroon import AROON_BLOCKS
from lab.block_bands import (
    CloseOverBandAfterSqueeze,
    CloseOverEmas,
    CloseUnderEma,
    PercentBOver,
    PercentBUnderRun,
    TrendTemplate,
)
from lab.block_base import DAYS_RANGE, Block, Kind, Param, Spot
from lab.block_box import DarvasBreakout, DarvasStop
from lab.block_breadth import BreadthThrust
from lab.block_cards import CARD_BLOCKS
from lab.block_cci import CCI_BLOCKS
from lab.block_chaikin import CHAIKIN_BLOCKS
from lab.block_daily import OverDailyEma
from lab.block_either import table as _either
from lab.block_months import (
    MonthEndNotOverAgo,
    MonthEndNotOverAverage,
    MonthEndOverAgo,
    MonthEndOverAverage,
)
from lab.block_oscillators import OSCILLATOR_BLOCKS
from lab.block_own import own_parts
from lab.block_pnf import SPOTS as PNF_BLOCKS
from lab.block_resting import RESTING_STOPS
from lab.block_sequential import BuyCountdown, SellSetup
from lab.block_stops import WALKED_STOPS
from lab.block_swing import TurtleSoup, UnderEntryLow
from lab.block_trend import table as _trend
from lab.block_vwap import table as _vwap
from lab.blocks_parts import BigMove, RisingScore
from lab.blocks_parts import (
    LogSlope as LogSlope,  # noqa: PLC0414 - re-exported: callers import it from here
)


class HighestHigh(Block):
    """Fires on a close over the highest high of the `n` bars before."""

    def __init__(self, n: int) -> None:
        self._highs = _Window(n)

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        fires = self._highs.full and bar.close > self._highs.high()
        self._highs.add(bar.high)
        return fires


class HighestHighOnVolume(Block):
    """Fires on a close over the highest high of the `n` bars before, the day's volume at least
    `pct` per cent of the average volume of those bars (Zanger's heavy volume)."""

    def __init__(self, n: int, pct: int) -> None:
        self._highs, self._volumes, self._heavy = _Window(n), _Window(n), Decimal(pct) / 100

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        fires = (
            self._highs.full
            and bar.close > self._highs.high()
            and Decimal(bar.volume) >= self._heavy * self._volumes.mean()
        )
        self._highs.add(bar.high)
        self._volumes.add(Decimal(bar.volume))
        return fires


class LowestLow(Block):
    """Fires on a close under the lowest low of the `n` bars before."""

    def __init__(self, n: int) -> None:
        self._lows = _Window(n)

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        fires = self._lows.full and bar.close < self._lows.low()
        self._lows.add(bar.low)
        return fires


class _Closes(Block):
    """The last `n` closes, this bar's included; `test` is told the close and the window."""

    def __init__(self, n: int, test: Callable[[Decimal, _Window], bool]) -> None:
        self._closes, self._test = _Window(n), test

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        self._closes.add(bar.close)
        return self._closes.full and self._test(bar.close, self._closes)


def _lowest(close: Decimal, closes: _Window) -> bool:
    """Whether the close is the lowest of the window's closes."""
    return close <= closes.low()


def _highest(close: Decimal, closes: _Window) -> bool:
    """Whether the close is the highest of the window's closes."""
    return close >= closes.high()


class _Average(Block):
    """A plain average of the close over `n` bars; `fires` is told the close and the average."""

    def __init__(self, n: int, test: Callable[[Decimal, Decimal], bool]) -> None:
        self._closes, self._test = _Window(n), test

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        self._closes.add(bar.close)
        return self._closes.full and self._test(bar.close, self._closes.mean())


class CloseOverRisingAverage(Block):
    """Fires on a close over its `n`-bar average, this bar's included, when that average is
    higher than it was `ago` bars before (Weinstein's stage 2)."""

    def __init__(self, n: int, ago: int) -> None:
        self._closes = _Window(n)
        self._means: deque[Decimal] = deque(maxlen=ago + 1)

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        self._closes.add(bar.close)
        if not self._closes.full:
            return False
        mean = self._closes.mean()
        self._means.append(mean)
        return len(self._means) == self._means.maxlen and mean > self._means[0] and bar.close > mean


class LowerRun(Block):
    """Fires after `n` bars in a row, this one the last, each with a lower high and a lower low
    than the bar before it."""

    def __init__(self, n: int) -> None:
        self._n, self._run = n, 0
        self._last: Bar | None = None

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        last, self._last = self._last, bar
        lower = last is not None and bar.high < last.high and bar.low < last.low
        self._run = self._run + 1 if lower else 0
        return self._run >= self._n


class _RangeEdge(Block):
    """Fires when the close lies within `pct` per cent of the range of the last `n` bars (this
    one's included), measured from its bottom or from its top. No range, no firing."""

    def __init__(self, n: int, pct: int, from_top: bool) -> None:
        self._highs, self._lows = _Window(n), _Window(n)
        self._pct, self._from_top = pct, from_top

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        self._highs.add(bar.high)
        self._lows.add(bar.low)
        if not self._highs.full:
            return False
        top, bottom = self._highs.high(), self._lows.low()
        gap = top - bar.close if self._from_top else bar.close - bottom
        return top > bottom and 100 * gap <= self._pct * (top - bottom)


class _Channel(Block):
    """The channel of the `n` bars before a bar: its highest high and lowest low, taken in
    after the bar is judged. Subclasses say what the bar does against it."""

    def __init__(self, n: int) -> None:
        self._highs, self._lows = _Window(n), _Window(n)

    def judge(self, bar: Bar, high: Decimal, low: Decimal) -> bool:
        """Whether the bar fires against a full channel from `low` to `high`."""
        raise NotImplementedError

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        fires = self._highs.full and self.judge(bar, self._highs.high(), self._lows.low())
        self._highs.add(bar.high)
        self._lows.add(bar.low)
        return fires


class CloseAtRangeLow(_Channel):
    """Fires on a close at or under the lowest low of the `n` bars before, when that channel
    is a range: its width at most a tenth of its midpoint."""

    def judge(self, bar: Bar, high: Decimal, low: Decimal) -> bool:
        """Whether the close is at the low of a channel narrow enough to be a range."""
        return high - low <= (high + low) / 20 and bar.close <= low


class CloseAtMidpoint(_Channel):
    """Fires on a close at or over the midpoint of the channel of the `n` bars before."""

    def judge(self, bar: Bar, high: Decimal, low: Decimal) -> bool:
        """Whether the close is at or over the channel's midpoint."""
        return bar.close >= (high + low) / 2


class _Keltner(Block):
    """The band of the last `n` bars, this one's included: the average of the typical price
    (high, low and close over three) plus or minus the average of the range. It is compared
    on sums times 3n, never divided, so a close exactly on the band is not beyond it."""

    def __init__(self, n: int, upper: bool) -> None:
        self._bars: deque[tuple[Decimal, Decimal]] = deque(maxlen=n)
        self._upper = upper

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the close is over the upper band or under the lower."""
        self._bars.append((bar.high + bar.low + bar.close, 3 * (bar.high - bar.low)))
        if len(self._bars) < (self._bars.maxlen or 0):
            return False
        typical, width = (sum(part, ZERO) for part in zip(*self._bars, strict=True))
        close = 3 * len(self._bars) * bar.close
        return close > typical + width if self._upper else close < typical - width


class CloseUnderCloseAgo(Block):
    """Fires on a close under the close `n` bars before: a loser of the last `n` sessions."""

    def __init__(self, n: int) -> None:
        self._closes: deque[Decimal] = deque(maxlen=n)

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        fires = len(self._closes) == self._closes.maxlen and bar.close < self._closes[0]
        self._closes.append(bar.close)
        return fires


class TimeStop(Block):
    """Fires once the position has been seen held for `n` bars, however it stands."""

    def __init__(self, n: int) -> None:
        self._n, self._held = n, 0

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        self._held = self._held + 1 if holding else 0
        return self._held >= self._n


class TrailingStop(Block):
    """Fires on a close `pct` per cent or more under the highest close since the position was
    first seen held. Nothing while the position is not held."""

    def __init__(self, pct: Decimal) -> None:
        self._keep = 1 - pct / 100
        self._peak: Decimal | None = None

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        if not holding:
            self._peak = None
            return False
        self._peak = bar.close if self._peak is None else max(self._peak, bar.close)
        return bar.close <= self._peak * self._keep


class Always(Block):
    """Fires on every bar: the filter that forbids nothing, the entry that buys every close."""

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        return True


class Never(Block):
    """Fires on no bar: the stop that never stops, the exit that never leaves."""

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        return False


_PCT = Param(int, 1, 50)
_AGO = Param(int, 1, 50)
_HEAVY = Param(int, 101, 500)
_LOW, _HIGH = Param(int, 1, 49), Param(int, 51, 99)
_DEVS = Param(Decimal, 1, 4)  #: a band's deviations wide: Bollinger's 2, his 1.5 to 2.5
_above = partial(_Average, test=gt)
_near_low, _near_high = partial(_RangeEdge, from_top=False), partial(_RangeEdge, from_top=True)
#: The one list of blocks by name; a spec names these and no others.
BLOCKS: Mapping[str, Spot] = {
    **own_parts(),  #: every part written in a file of its own, lab.block_own; first, so refused
    "highest_high": Spot(Kind.ENTRY, HighestHigh, {"n": DAYS_RANGE}),
    "highest_high_on_volume": Spot(
        Kind.ENTRY, HighestHighOnVolume, {"n": DAYS_RANGE, "pct": _HEAVY}
    ),
    "close_over_band_after_squeeze": Spot(
        Kind.ENTRY, CloseOverBandAfterSqueeze, {"n": DAYS_RANGE, "look": DAYS_RANGE, "k": _DEVS}
    ),
    "close_over_rising_average": Spot(
        Kind.ENTRY, CloseOverRisingAverage, {"n": DAYS_RANGE, "ago": _AGO}
    ),
    "lower_run": Spot(Kind.ENTRY, LowerRun, {"n": DAYS_RANGE}),
    "month_end_over_average": Spot(Kind.ENTRY, MonthEndOverAverage, {"n": DAYS_RANGE}),
    "month_end_not_over_average": Spot(Kind.EXIT, MonthEndNotOverAverage, {"n": DAYS_RANGE}),
    "month_end_over_ago": Spot(Kind.ENTRY, MonthEndOverAgo, {"n": _AGO}),
    "month_end_not_over_ago": Spot(Kind.EXIT, MonthEndNotOverAgo, {"n": _AGO}),
    "close_at_range_low": Spot(Kind.ENTRY, CloseAtRangeLow, {"n": DAYS_RANGE}),
    #: A close the lowest of the last `n` closes (Connors' Double 7's buy).
    "close_lowest_of": Spot(Kind.ENTRY, partial(_Closes, test=_lowest), {"n": DAYS_RANGE}),
    #: A close the highest of the last `n` closes (Connors' Double 7's sell).
    "close_highest_of": Spot(Kind.EXIT, partial(_Closes, test=_highest), {"n": DAYS_RANGE}),
    "close_over_keltner_band": Spot(Kind.ENTRY, partial(_Keltner, upper=True), {"n": DAYS_RANGE}),
    "close_under_keltner_band": Spot(Kind.EXIT, partial(_Keltner, upper=False), {"n": DAYS_RANGE}),
    "percent_b_under_run": Spot(
        Kind.ENTRY, PercentBUnderRun, {"n": DAYS_RANGE, "pct": _LOW, "run": _AGO}
    ),
    "percent_b_over": Spot(Kind.EXIT, PercentBOver, {"n": DAYS_RANGE, "pct": _HIGH}),
    "close_under_close_ago": Spot(Kind.ENTRY, CloseUnderCloseAgo, {"n": DAYS_RANGE}),
    "close_at_midpoint": Spot(Kind.EXIT, CloseAtMidpoint, {"n": DAYS_RANGE}),
    #: A close in the bottom `pct` per cent of the last `n` bars' range.
    "close_near_range_low": Spot(Kind.ENTRY, _near_low, {"n": DAYS_RANGE, "pct": _PCT}),
    #: A close in the top `pct` per cent of the last `n` bars' range.
    "close_near_range_high": Spot(Kind.EXIT, _near_high, {"n": DAYS_RANGE, "pct": _PCT}),
    #: A close over its `n`-bar average, this bar's included. As a filter: an uptrend.
    "close_over_average": Spot(Kind.EXIT, _above, {"n": DAYS_RANGE}),
    "ratio_over_average": Spot(Kind.ENTRY, _above, {"n": DAYS_RANGE}),  #: on ratio bars
    "rising_score": Spot(Kind.ENTRY, RisingScore, {"n": DAYS_RANGE, "pct": _PCT}),
    "big_move": Spot(Kind.STOP, BigMove, {"n": DAYS_RANGE, "pct": _PCT}),
    #: A close at or under its `n`-bar average, this bar's included.
    "close_at_or_under_average": Spot(Kind.EXIT, partial(_Average, test=le), {"n": DAYS_RANGE}),
    "lowest_low": Spot(Kind.EXIT, LowestLow, {"n": DAYS_RANGE}),
    #: A close under its `n`-bar average, this bar's included.
    "close_below_average": Spot(Kind.EXIT, partial(_Average, test=lt), {"n": DAYS_RANGE}),
    "trailing_stop": Spot(Kind.STOP, TrailingStop, {"pct": Param(Decimal, 1, 50)}),
    "time_stop": Spot(Kind.STOP, TimeStop, {"n": DAYS_RANGE}),
    "no_exit": Spot(Kind.EXIT, Never, {}),
    "no_stop": Spot(Kind.STOP, Never, {}),
    "close_above_average": Spot(Kind.FILTER, _above, {"n": DAYS_RANGE}),
    "over_daily_ema": Spot(Kind.FILTER, OverDailyEma, {"n": DAYS_RANGE}),  #: an hourly row's day
    "close_over_emas": Spot(Kind.FILTER, CloseOverEmas, {"n": DAYS_RANGE, "slow": DAYS_RANGE}),
    "close_under_ema": Spot(Kind.EXIT, CloseUnderEma, {"n": DAYS_RANGE}),
    "turtle_soup": Spot(Kind.ENTRY, TurtleSoup, {"n": DAYS_RANGE, "gap": _AGO}),
    "under_entry_low": Spot(Kind.STOP, UnderEntryLow, {}),
    "td_buy_countdown": Spot(Kind.ENTRY, BuyCountdown, {"n": DAYS_RANGE}),
    "td_sell_setup": Spot(Kind.EXIT, SellSetup, {"n": DAYS_RANGE}),
    "breadth_thrust": Spot(Kind.ENTRY, BreadthThrust, {}),  #: on ratio bars
    "darvas_box": Spot(Kind.ENTRY, DarvasBreakout, {"n": DAYS_RANGE}),
    "darvas_stop": Spot(Kind.STOP, DarvasStop, {"n": DAYS_RANGE}),
    "no_filter": Spot(Kind.FILTER, Always, {}),
    "every_close": Spot(Kind.ENTRY, Always, {}),  #: row 101's overnight baseline, the control
    "trend_template": Spot(Kind.FILTER, TrendTemplate, {}),
    **AROON_BLOCKS,  #: the Aroon cross, lab.block_aroon
    **CHAIKIN_BLOCKS,  #: the Chaikin money flow, lab.block_chaikin
    **CCI_BLOCKS,  #: the house CCI's falling through, lab.block_cci
    **PNF_BLOCKS,  #: point-and-figure's double top breakout, lab.block_pnf
    **_either(_Average, CloseUnderEma, TimeStop),  #: whichever exit comes first
    **_vwap(DAYS_RANGE),  #: the VWAP family, its own table in lab.block_vwap
    **OSCILLATOR_BLOCKS,
    **CARD_BLOCKS,  #: what the faithful cards' daily rows need, its own table in lab.block_cards
    **WALKED_STOPS,  #: his three stops, walked with the position (lab.block_stops)
    **RESTING_STOPS,  #: the same as orders resting at the broker (lab.block_resting)
    **_trend(DAYS_RANGE, _PCT),  #: the trend family, its own table in lab.block_trend
}


def _unshadowed(listed: Mapping[str, Spot], own: Mapping[str, Spot]) -> tuple[str, ...]:
    """The names of the parts of files of their own, every one still the list's: a name the list
    already gives is refused by that name."""
    taken = sorted(name for name, spot in own.items() if listed[name] is not spot)
    if taken:
        raise ValueError(
            f"lab/blocks.py already lists {', '.join(taken)}: a file of its own gave it"
        )
    return tuple(own)


OWN_NAMES = _unshadowed(BLOCKS, own_parts())  #: the list's parts that files of their own gave
