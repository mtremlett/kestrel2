"""The trend family's blocks (`lab.block_trend`, fired by `lab.fast_trend`): each one's known
answer on a hand-worked series, by both engines, and the two engines agreeing on the golden data."""

from __future__ import annotations

from decimal import Decimal

from test_lab_fast import _series
from test_lab_grid import _desk as _desk_holds
from test_strategy import _bars

from desk.store import Bar
from lab import blocks, fast, grid, spec
from lab.block_base import Kind
from lab.fast_bands import Params

#: name, settings, closes, the bars it fires on. Worked by hand: the 2-bar EMA weighs a close
#: 2/3 and starts on the 2nd bar, the 3-bar 1/2 on the 3rd, the 4-bar 2/5 on the 4th.
#: Crosses: EMA2 10.5, 9.5, 11.83, 8.61 against EMA3 -, 10, 11.5, 9.25 (under, over, under).
#: Stack: EMA2 12.5 > EMA3 12 > EMA4 11.5 on the 4th bar, then EMA2 10.83 < EMA3 11 (broken).
#: Over: EMA3 11 under 12, 10 over 9, 11.5 under 13.
#: Off: EMA3 10, then 7.5 for a close of 5 (a third under); 8 for a close of 6 (25%: not more).
#: RSI2 (Wilder): gains 0.5, 1.25, 0.625, 2.31 against losses 0.5, 0.25, 1.625, 0.81, so 50,
#: 83.3, 27.8, 74: over 60 on the 3rd and 5th bars, from under it on the bar before; back
#: under on the 4th; at or under on the 2nd and 4th.
#: Reclaim: EMA2 11.5, 9.83, 11.94 against closes 12, 9, 13 (back over on the 5th bar, over EMA3
#: 11.5); on 14, 15, 14, 6, 9 the close is back over EMA2's 8.91 but under EMA3's 9.58: no buy.
KNOWN: tuple[tuple[str, Params, list[int], list[int]], ...] = (
    ("ema_cross_over", {"n": 2, "slow": 3}, [10, 11, 9, 13, 7], [3]),
    ("ema_cross_under", {"n": 2, "slow": 3}, [10, 11, 9, 13, 7], [4]),
    ("ema_cross_under", {"n": 2, "slow": 3}, [10, 11, 13, 9, 7], [3]),
    ("ema_stack", {"a": 2, "b": 3, "c": 4}, [10, 11, 12, 13, 10], [3]),
    ("ema_stack_broken", {"a": 2, "b": 3, "c": 4}, [10, 11, 12, 13, 10], [4]),
    ("close_over_ema", {"n": 3}, [10, 11, 12, 9, 13], [2, 4]),
    ("close_off_ema", {"n": 3, "pct": 25}, [10, 10, 10, 5, 13], [3]),
    ("close_off_ema", {"n": 3, "pct": 25}, [10, 10, 10, 6], []),  #: exactly 25%: not more
    ("close_under_ema_stop", {"n": 3}, [10, 11, 12, 9, 13], [3]),
    ("rsi_cross_over", {"n": 2, "pct": 60}, [10, 11, 10, 12, 9, 13], [3, 5]),
    ("rsi_cross_under", {"n": 2, "pct": 60}, [10, 11, 10, 12, 9, 13], [4]),
    ("rsi_at_or_under", {"n": 2, "pct": 60}, [10, 11, 10, 12, 9, 13], [2, 4]),
    ("close_reclaims_ema", {"n": 3, "fast": 2}, [10, 11, 12, 9, 13], [4]),
    ("close_reclaims_ema", {"n": 3, "fast": 2}, [14, 15, 14, 6, 9], []),
)
ST: Params = {"n": 10, "mult": Decimal(3)}
#: MACD (Appel): the line, EMA2 less EMA3, is -0.5, 0.33, -0.64 on the crosses' series above.
#: ADX (Wilder) at 2, each bar's high and low the close's move: up moves 1, 1, 1, 0, 2, down 0,
#: 0, 0, 1, 0, smoothed 1, 1, 0.5, 1.25 and 0, 0, 0.5, 0.25; DX 100, 100, 0, 66.7; ADX 100, 50, 58.3
MACD_ADX: tuple[tuple[str, Params, list[int], list[int]], ...] = (
    ("macd_over_zero", {"n": 2, "slow": 3}, [10, 11, 9, 13, 7], [3]),
    ("macd_under_zero", {"n": 2, "slow": 3}, [10, 11, 9, 13, 7], [4]),
    ("adx_over", {"n": 2, "pct": 55}, [10, 11, 12, 13, 12, 14], [3, 5]),
    ("adx_over", {"n": 2, "pct": 30}, [10, 10, 10, 10, 10], []),  #: no move: no direction
    #: lab.published's Supertrend case at a reach of 0.5: bands 97 and 103 after ten days; 110
    #: buys; its lower band 110 - 3 x 1.95 = 104.15, carried, under 102 and 100: both sell
    ("supertrend_up", ST, [100] * 10 + [110, 102, 100], [10]),
    ("supertrend_down", ST, [100] * 10 + [110, 102, 100], [11, 12]),
    #: Keltner at 3 and 3: true ranges of 1 then 10.5 make 4.17, the average 15, so 20 is over
    #: the band's 19.17 at 1 true range; under its 23.33 at 2
    ("close_over_keltner_atr", {"n": 3, "atr": 3, "mult": Decimal(1)}, [10] * 5 + [20], [5]),
    ("close_over_keltner_atr", {"n": 3, "atr": 3, "mult": Decimal(2)}, [10] * 5 + [20], []),
)
#: Settings each block is held to the desk's engine with on every golden series.
GOLDEN: tuple[tuple[str, Params], ...] = (
    ("ema_cross_over", {"n": 9, "slow": 21}),
    ("ema_cross_under", {"n": 5, "slow": 20}),
    ("ema_stack", {"a": 5, "b": 10, "c": 20}),
    ("ema_stack_broken", {"a": 5, "b": 10, "c": 20}),
    ("close_over_ema", {"n": 20}),
    ("close_off_ema", {"n": 20, "pct": Decimal("1.5")}),
    ("close_back_over_ema", {"n": 20}),
    ("adx_over", {"n": 14, "pct": 25}),
    ("close_under_ema_stop", {"n": 20}),
    ("rsi_cross_over", {"n": 14, "pct": 50}),
    ("rsi_cross_under", {"n": 14, "pct": 50}),
    ("rsi_at_or_under", {"n": 14, "pct": 40}),
    ("close_reclaims_ema", {"n": 50, "fast": 10}),
    #: his SUPER_TREND's centre: 'jumpy 332' closes at 139 exactly on its upper band (bar 24)
    ("supertrend_up", {"n": 14, "mult": Decimal("2.5")}),
    ("supertrend_down", {"n": 14, "mult": Decimal("2.5")}),
    ("close_over_keltner_atr", {"n": 20, "atr": 10, "mult": Decimal("1.5")}),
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


#: His EMA_DISTANCE_REVERT at 3 bars and 0.5%: 998 is 0.2% under its seed 1000 (no buy); 990 is
#: 5 under the average's 995, 0.503% (buy); 991 is 4.5 under 995.5, 0.452% (no buy); 1000 is
#: back over the average's 997.5 (sell).
HALF = Decimal("0.5")
DISTANCE: tuple[tuple[str, Params, list[int], list[int]], ...] = (
    ("close_off_ema", {"n": 3, "pct": HALF}, [1002, 1000, 998, 990, 1000], [3]),
    ("close_off_ema", {"n": 3, "pct": HALF}, [1002, 1000, 998, 991, 1000], []),
    ("close_back_over_ema", {"n": 3}, [1002, 1000, 998, 990, 1000], [4]),
)


def test_a_close_back_over_its_ema_sells_at_a_half_per_cent_distance() -> None:
    _known(DISTANCE)
    held = blocks.BLOCKS["close_off_ema"].params["pct"]
    assert spec._number("close_off_ema pct", held, "0.5") == HALF
    assert blocks.BLOCKS["close_back_over_ema"].kind is Kind.EXIT


def test_fast_and_slow_agree_on_the_golden_data() -> None:
    for name, params in GOLDEN:
        fired = 0
        for label, bars in _series().items():
            found = fast.Shared(bars).fires(name, params).nonzero()[0].tolist()
            assert found == _desk(name, params, bars), (name, label)
            fired += len(found)
        assert fired, name  # a parity on nothing fired proves nothing


def test_the_supertrend_block_matches_the_desk_rule() -> None:
    """Bought on `supertrend_up`, sold on `supertrend_down`, it holds what the desk's
    `supertrend_10_3` holds after every bar; the fast engine fires as the blocks do wherever
    it answers (it refuses a close exactly on a band, as the grid does)."""
    answered = 0
    for label, bars in _series().items():
        up, down = (blocks.BLOCKS[name].make(**ST) for name in ("supertrend_up", "supertrend_down"))
        held, ups, downs = [False], [], []
        for bar in bars:
            ups.append(up.see(bar, held[-1]))
            downs.append(down.see(bar, held[-1]))
            held.append(not downs[-1] if held[-1] else ups[-1])
        assert held[1:] == _desk_holds(bars)["supertrend_10_3"], label
        try:
            shared = fast.Shared(bars)
            fired = [
                shared.fires(name, ST).tolist() for name in ("supertrend_up", "supertrend_down")
            ]
        except grid.TooClose:
            continue
        assert fired == [ups, downs], label
        answered += any(ups) and any(downs)
    assert answered, "a parity on nothing fired proves nothing"


def test_the_fast_adx_after_a_long_flat_run_matches_the_desk_or_refuses() -> None:
    """Seven moving bars then 1,300 flat: the desk's exact smoothing keeps the moves' ratio, so
    its ADX stays over; floating point decays it to nothing, so the fast engine refuses."""
    params: Params = {"n": 2, "pct": 20}
    for moves in ([10, 11, 12, 13, 12, 14, 15], [10, 9, 8, 9, 8, 7, 6]):
        bars = _bars(moves + [moves[-1]] * 1300)
        assert _desk("adx_over", params, bars)[-1] == len(bars) - 1, moves
        try:
            fired = fast.Shared(bars).fires("adx_over", params).nonzero()[0].tolist()
        except grid.TooClose:
            continue
        assert fired == _desk("adx_over", params, bars), moves
