"""The trend family's blocks (`lab.block_trend`, fired by `lab.fast_trend`): each one's known
answer on a hand-worked series, by both engines, and the two engines agreeing on the golden data."""

from __future__ import annotations

from test_lab_fast import _series
from test_strategy import _bars

from desk.store import Bar
from lab import blocks, fast
from lab.fast_bands import Params

#: name, settings, closes, the bars it fires on. Worked by hand: the 2-bar EMA weighs a close
#: 2/3 and starts on the 2nd bar, the 3-bar 1/2 on the 3rd, the 4-bar 2/5 on the 4th.
#: Crosses: EMA2 10.5, 9.5, 11.83, 8.61 against EMA3 -, 10, 11.5, 9.25 (under, over, under).
#: Stack: EMA2 12.5 > EMA3 12 > EMA4 11.5 on the 4th bar, then EMA2 10.83 < EMA3 11.
#: Off: EMA3 10, then 7.5 for a close of 5 (a third under); 8 for a close of 6 (25%: not more).
KNOWN: tuple[tuple[str, Params, list[int], list[int]], ...] = (
    ("ema_cross_over", {"n": 2, "slow": 3}, [10, 11, 9, 13, 7], [3]),
    ("ema_cross_under", {"n": 2, "slow": 3}, [10, 11, 9, 13, 7], [4]),
    ("ema_cross_under", {"n": 2, "slow": 3}, [10, 11, 13, 9, 7], [3]),
    ("ema_stack", {"a": 2, "b": 3, "c": 4}, [10, 11, 12, 13, 10], [3]),
    ("close_off_ema", {"n": 3, "pct": 25}, [10, 10, 10, 5, 13], [3]),
    ("close_off_ema", {"n": 3, "pct": 25}, [10, 10, 10, 6], []),  #: exactly 25%: not more
)
#: MACD (Appel): the line, EMA2 less EMA3, is -0.5, 0.33, -0.64 on the crosses' series above.
#: ADX (Wilder) at 2, each bar's high and low the close's move: up moves 1, 1, 1, 0, 2, down 0,
#: 0, 0, 1, 0, smoothed 1, 1, 0.5, 1.25 and 0, 0, 0.5, 0.25; DX 100, 100, 0, 66.7; ADX 100, 50, 58.3
MACD_ADX: tuple[tuple[str, Params, list[int], list[int]], ...] = (
    ("macd_over_zero", {"n": 2, "slow": 3}, [10, 11, 9, 13, 7], [3]),
    ("macd_under_zero", {"n": 2, "slow": 3}, [10, 11, 9, 13, 7], [4]),
    ("adx_over", {"n": 2, "pct": 55}, [10, 11, 12, 13, 12, 14], [3, 5]),
    ("adx_over", {"n": 2, "pct": 30}, [10, 10, 10, 10, 10], []),  #: no move: no direction
)
#: Settings each block is held to the desk's engine with on every golden series.
GOLDEN: tuple[tuple[str, Params], ...] = (
    ("ema_cross_over", {"n": 9, "slow": 21}),
    ("ema_cross_under", {"n": 5, "slow": 20}),
    ("ema_stack", {"a": 5, "b": 10, "c": 20}),
    ("close_off_ema", {"n": 20, "pct": 3}),
    ("adx_over", {"n": 14, "pct": 25}),
)


def _desk(name: str, params: Params, bars: tuple[Bar, ...]) -> list[int]:
    """The bars the desk's own block fires on."""
    block = blocks.BLOCKS[name].make(**params)
    return [k for k, bar in enumerate(bars) if block.see(bar, False)]


def _known(cases: tuple[tuple[str, Params, list[int], list[int]], ...]) -> None:
    """Each case fires on its hand-worked bars, in both engines."""
    for name, params, closes, wants in cases:
        bars = _bars(closes)
        assert _desk(name, params, bars) == wants, (name, closes)
        if closes[-1] != 6:  # the tie is too close for floating point: the desk decides it
            got = fast.Shared(bars).fires(name, params).nonzero()[0].tolist()
            assert got == wants, (name, closes)


def test_ema_cross_and_stack_known_answers() -> None:
    _known(KNOWN)


def test_macd_and_adx_known_answers() -> None:
    _known(MACD_ADX)


def test_fast_and_slow_agree_on_the_golden_data() -> None:
    for name, params in GOLDEN:
        fired = 0
        for label, bars in _series().items():
            found = fast.Shared(bars).fires(name, params).nonzero()[0].tolist()
            assert found == _desk(name, params, bars), (name, label)
            fired += len(found)
        assert fired, name  # a parity on nothing fired proves nothing
