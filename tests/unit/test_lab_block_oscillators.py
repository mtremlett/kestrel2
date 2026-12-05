"""The oscillator blocks, known answers on hand-made bars: the block and the fast engine fire on
exactly the bars the definition fixes, a value exactly on its level is not beyond it, and a
flat window fires nothing."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest
from test_strategy import _jumpy

from desk.store import Bar
from lab import fast, grid
from lab.block_oscillators import RSI_DIGITS, _Rsi
from lab.blocks import BLOCKS

#: n = 3 from bar 2: a flat window, then CCI +100, -50, -50, -100 and z +1.41, -0.71, -0.71, -1.41.
CLOSES = (10, 10, 10, 13, 10, 10, 7)


def _bars(closes: list[int] | tuple[int, ...], volumes: tuple[int, ...] = ()) -> list[Bar]:
    """One bar a day from 1 Jan 2020, open, high, low and close all at its close, its volume
    from `volumes` or 1000."""
    return [
        Bar(date(2020, 1, 1) + timedelta(n), Decimal(c), Decimal(c), Decimal(c), Decimal(c), v)
        for n, (c, v) in enumerate(zip(closes, volumes or (1000,) * len(closes), strict=True))
    ]


BARS = _bars(CLOSES)
BIG = 20_000_000_000_000


@pytest.mark.parametrize(
    ("name", "params", "answer"),
    [
        ("cci_over", {"n": 3, "level": 99}, "0001000"),
        ("cci_over", {"n": 3, "level": 100}, "0000000"),  # exactly on the level
        ("cci_under", {"n": 3, "level": 50}, "0000001"),  # -50 is not under -50
        ("cci_under", {"n": 3, "level": 0}, "0000111"),  # the flat window has no CCI
        ("zscore_over", {"n": 3, "z": Decimal(1)}, "0001000"),
        ("zscore_over", {"n": 3, "z": Decimal("1.5")}, "0000000"),
        ("zscore_under", {"n": 3, "z": Decimal("0.5")}, "0000111"),
        ("zscore_under", {"n": 3, "z": Decimal(1)}, "0000001"),
        ("zscore_under", {"n": 3, "z": Decimal(0)}, "0000111"),  # the flat window has no z
    ],
)
def test_cci_and_zscore_known_answers(
    name: str, params: dict[str, int | Decimal], answer: str
) -> None:
    block = BLOCKS[name].make(**params)
    assert "".join("1" if block.see(bar, False) else "0" for bar in BARS) == answer
    fired = fast.Shared(BARS).fires(name, params).tolist()
    assert "".join("1" if f else "0" for f in fired) == answer


@pytest.mark.parametrize(
    ("name", "params", "closes"),
    [  # n = 400 near 2e13: a true CCI gap of 1 the float sum loses
        ("cci_over", {"n": 400, "level": 0}, [BIG] * 5 + [BIG + 398] + [BIG] * 393 + [BIG + 1]),
        (
            "zscore_over",
            {"n": 5, "z": Decimal(2)},
            [2993482097694547] * 4 + [2993482106674993],
        ),  # z = 2
    ],
)
def test_a_value_the_float_cannot_call_is_refused_never_guessed(
    name: str, params: dict[str, int | Decimal], closes: list[int]
) -> None:
    """Where only the exact block can tell, the fast engine refuses with TooClose."""
    with pytest.raises(grid.TooClose):
        fast.Shared(_bars(closes)).fires(name, params)


#: n = 3: RSI 100 three times (a flat window), then 66.7, 83.3, 39.2, 51.9, 75.25, 50.7, 60.4,
#: and from bar 6 a Stoch RSI of 0, exactly 50, 0, 28.8, 100, 0, 39.5; n = 2: RSI exactly 50 on
#: bars 6 and 9.
RISE = (10, 11, 12, 13, 14, 15, 14, 16, 13, 14, 17, 15, 16)
STILL = (100, 100, 99, 97, 97, 99, 101, 101, 101, 101)
#: n = 2, money close x volume: +12, -22, 0, +13, -48, +48, 0, 0, so from bar 2 an MFI of 35.3, 0,
#: 100, 21.3, exactly 50, 100, and none on bar 8 (no money moved).
MONEY = _bars((10, 12, 11, 11, 13, 12, 16, 16, 16), (5, 1, 2, 3, 1, 4, 3, 1, 1))
HUGE = tuple(30_000_000_000_000_000 + d for d in (0, -10, -16, 10, -12, 10, 4))


@pytest.mark.parametrize(
    ("name", "params", "answer", "tie", "bars"),
    [
        ("stoch_rsi_under", {"n": 3, "pct": 30}, "0000001011010", False, _bars(RISE)),
        ("stoch_rsi_under", {"n": 3, "pct": 50}, "0000001011011", True, _bars(RISE)),  # nor under
        (
            "stoch_rsi_under",
            {"n": 3, "pct": 1},
            "0000001010010",
            False,
            _bars(RISE),
        ),  # the flat window: none
        ("stoch_rsi_over", {"n": 3, "pct": 99}, "0000000000100", False, _bars(RISE)),
        ("stoch_rsi_over", {"n": 3, "pct": 50}, "0000000000100", True, _bars(RISE)),
        # RSIs all exactly 1500/19 on bars 6 to 9: flat windows, whatever the quotients' dust
        ("stoch_rsi_under", {"n": 3, "pct": 34}, "0" * 10, True, _bars(STILL)),
        ("stoch_rsi_over", {"n": 3, "pct": 74}, "0000010", True, _bars(HUGE)),  # not whole
        ("mfi_under", {"n": 2, "pct": 30}, "000101000", False, MONEY),
        ("mfi_under", {"n": 2, "pct": 50}, "001101000", False, MONEY),  # 50 is not under 50
        ("mfi_over", {"n": 2, "pct": 50}, "000010010", False, MONEY),  # nor over: exact, called
        ("mfi_over", {"n": 3, "pct": 50}, "0000010", True, _bars(HUGE)),  # not whole
    ],
)
def test_stoch_rsi_mfi_and_rsi_over_known_answers(  # rsi_over: the next test
    name: str, params: dict[str, int | Decimal], answer: str, tie: bool, bars: list[Bar]
) -> None:
    """A value exactly on its level, or prices the float cannot hold, only the exact block can
    call: the fast engine refuses them."""
    block = BLOCKS[name].make(**params)
    assert "".join("1" if block.see(bar, False) else "0" for bar in bars) == answer
    if tie:
        with pytest.raises(grid.TooClose):
            fast.Shared(bars).fires(name, params)
    else:
        fired = fast.Shared(bars).fires(name, params).tolist()
        assert "".join("1" if f else "0" for f in fired) == answer


@pytest.mark.parametrize(
    ("params", "answer", "bars"),
    [
        ({"n": 3, "pct": 75}, "0001110100100", _bars(RISE)),
        ({"n": 2, "pct": 50}, "0011110100101", _bars(RISE)),  # exactly 50 on bars 6, 9: not over
        ({"n": 2, "pct": 56}, "000", _bars((100, 114, 103))),  # gain 7, loss 5.5: exactly 56
        (
            {"n": 7, "pct": 50},
            "0000000001111111111101011110100000001110101100000000" "1111111010011111111111111111",
            _jumpy(10),
        ),  # 11 gained, 11 lost: 50 on bars 7, 8
    ],
)
def test_the_rsi_is_exact_at_its_known_answers_and_ties(
    params: dict[str, int], answer: str, bars: list[Bar] | tuple[Bar, ...]
) -> None:
    """Wilder's RSI, kept exact, hits its known answers in both engines: the fast engine calls a
    tie at whole prices with the block's exact RSI, and refuses one it cannot hold whole."""
    block = BLOCKS["rsi_over"].make(**params)
    assert "".join("1" if block.see(bar, False) else "0" for bar in bars) == answer
    fired = fast.Shared(list(bars)).fires("rsi_over", params).tolist()
    assert "".join("1" if f else "0" for f in fired) == answer
    with pytest.raises(grid.TooClose):
        fast.Shared(_bars(HUGE)).fires("rsi_over", {"n": 3, "pct": 50})


def test_the_rsi_holds_its_numbers_to_a_bounded_size() -> None:
    """Wilder's smoothing, exact while it fits, keeps its numbers to `RSI_DIGITS` over 400
    bars of cents: a bar costs the same on the four-hundredth as the first (counted, not timed)."""
    rsi = _Rsi(14)
    held = [rsi.add(Decimal(1000 + k * k % 97) / 100) for k in range(400)]
    sizes = [len(v.gain.as_tuple().digits + v.loss.as_tuple().digits) for v in held if v]
    assert len(sizes) == 386 and max(sizes) <= 2 * RSI_DIGITS
