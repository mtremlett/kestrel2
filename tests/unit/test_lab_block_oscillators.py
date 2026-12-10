"""The oscillator blocks, known answers on hand-made bars: the block and the fast engine fire on
exactly the bars the definition fixes, a value exactly on its level is not beyond it, and a
flat window fires nothing."""

from __future__ import annotations

import fractions
import sys
from collections import deque
from datetime import date, timedelta
from decimal import Decimal
from fractions import Fraction
from types import FrameType

import pytest
from test_strategy import _jumpy

from desk.store import Bar
from lab import block_base, fast, grid
from lab.block_oscillators import OSCILLATOR_BLOCKS, RsiValue, Unsure, _Rsi
from lab.block_stops import WALKED_STOPS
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


def test_a_line_crossing_its_cci_level_up_buys_on_that_bar_alone() -> None:
    """CCI at 3 of 10, 9, 8, 9, 11, 13, 15 is -100, 50, then 100 three times: it crosses 99 up
    on bar 4 alone and 40 on bar 3 alone, and the cross is a buy (his CCI_TREND)."""
    bars = _bars((10, 9, 8, 9, 11, 13, 15))
    for level, answer in ((99, "0000100"), (40, "0001000")):
        block = BLOCKS["cci_cross_over"].make(n=3, level=level)
        assert "".join("1" if block.see(bar, False) else "0" for bar in bars) == answer
        fired = fast.Shared(bars).fires("cci_cross_over", {"n": 3, "level": level}).tolist()
        assert "".join("1" if f else "0" for f in fired) == answer
    assert BLOCKS["cci_cross_over"].kind is block_base.Kind.ENTRY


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
NAMES = ("rsi_over", "stoch_rsi_over", "stoch_rsi_under")
FRACTIONS = fractions.__file__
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
    ("name", "answer"), [("mfi_under", "001100110"), ("mfi_over", "000011001")]
)
def test_mfi_reads_the_typical_price_of_bars_whose_high_low_and_close_differ(
    name: str, answer: str
) -> None:
    """(high, low, close) per bar, volume, 3 x typical T; n = 2, level 50:
    T 30 34 29 32 35 32 30 36 40; volumes 1 2 3 1 2 1 3 2 1; the flow is T x volume, signed by
    the rise or fall of T: +68 -87 +32 +70 -32 -90 +72 +40, so from bar 2 an MFI of
    68/155 = 43.9, 32/119 = 26.9, 102/102 = 100, 70/102 = 68.6, 0/122 = 0, 72/162 = 44.4,
    112/112 = 100. The close alone (10 12 9 12 11 10 10 12 14) falls on bar 4 where T rises
    and holds on bar 6 where T falls, so it would give other answers."""
    hlc = ((11, 9, 10), (13, 9, 12), (12, 8, 9), (12, 8, 12), (14, 10, 11), (13, 9, 10),
           (13, 7, 10), (15, 9, 12), (14, 12, 14))  # fmt: skip
    volumes = (1, 2, 3, 1, 2, 1, 3, 2, 1)
    bars = [
        Bar(date(2020, 1, 1) + timedelta(n), Decimal(c), Decimal(h), Decimal(lo), Decimal(c), v)
        for n, ((h, lo, c), v) in enumerate(zip(hlc, volumes, strict=True))
    ]
    params = {"n": 2, "pct": 50}
    block = BLOCKS[name].make(**params)
    assert "".join("1" if block.see(bar, False) else "0" for bar in bars) == answer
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


def _exact_rsis(closes: list[Decimal], n: int) -> list[Fraction | None]:
    """Wilder's RSI by Fractions, unbounded: the reference the held RSI must never contradict."""
    out: list[Fraction | None] = [None] * n
    changes = [Fraction(b - a) for a, b in zip(closes, closes[1:], strict=False)]
    ups = [max(c, Fraction(0)) for c in changes]
    downs = [max(-c, Fraction(0)) for c in changes]
    gain, loss = sum(ups[:n], Fraction(0)) / n, sum(downs[:n], Fraction(0)) / n
    for i in range(n, len(changes) + 1):
        if i > n:
            gain, loss = (gain * (n - 1) + ups[i - 1]) / n, (loss * (n - 1) + downs[i - 1]) / n
        out.append(100 * gain / (gain + loss) if loss else Fraction(100))
    return out


def _walk(count: int) -> list[Bar]:
    """`count` bars of a walk from 10,000 in scrambled steps of -90 to 90 cents, flat for 20."""
    closes = [Decimal(10000)]
    for i in range(count - 1):
        closes.append(closes[-1] + (0 if 200 <= i < 220 else i * 7919 % 181 - 90) / Decimal(100))
    return [Bar(date(2020, 1, 1) + timedelta(k), c, c, c, c, 1000) for k, c in enumerate(closes)]


def _decisions(bars: list[Bar], n: int) -> dict[tuple[str, int], list[bool]]:
    """Each RSI over and Stoch RSI decision on `bars` at 30, 50 and 70, exactly, by Fractions."""
    windows: deque[Fraction] = deque(maxlen=n)
    out: dict[tuple[str, int], list[bool]] = {(k, p): [] for k in NAMES for p in (30, 50, 70)}
    for want in _exact_rsis([bar.close for bar in bars], n):
        if want is not None:
            windows.append(want)
        low, high = min(windows, default=Fraction(0)), max(windows, default=Fraction(0))
        for (name, pct), seen in out.items():
            gap = 100 * ((want or 0) - low) - pct * (high - low)
            seen.append(
                {
                    "rsi_over": want is not None and want > pct,
                    "stoch_rsi_over": len(windows) == n and high > low and gap > 0,
                    "stoch_rsi_under": len(windows) == n and high > low and gap < 0,
                }[name]
            )
    return out


def test_the_rsi_stays_bounded_in_size_and_sure_of_every_decision() -> None:
    """400 bars of a walk with a 20-bar flat stretch, long after the held digits first round:
    the RSI's numbers stay bounded (counted, never timed), and every RSI over, at or under and
    Stoch RSI decision, the flat stretch's equal windows included, is the exact one; a value
    its held digits cannot call is refused loudly (Unsure), never guessed."""
    bars, n = _walk(400), 14
    rsi, want = _Rsi(n), _decisions(bars, n)
    blocks = {key: BLOCKS[key[0]].make(n=n, pct=key[1]) for key in want}
    for i, bar in enumerate(bars):
        held = rsi.add(bar.close)
        if held is not None:
            assert all(len(d.as_tuple().digits) <= 40 for d in (held.gain, held.loss))
            assert -60 < held.gain.adjusted() < 10
            assert all(len(d.as_tuple().digits) < 200 for d in held.bounds()[1])
        for key, block in blocks.items():
            assert block.see(bar, False) == want[key][i], (bar.day, key)
    with pytest.raises(Unsure):
        RsiValue(Decimal(1), Decimal(1), Decimal("1E-30"), Decimal(0), 0).side(50)


def test_stoch_rsi_keeps_its_known_answers_with_no_fraction_per_bar() -> None:
    """1,200 bars of the walk through a Stoch RSI under 30 and one over 70 each decide as the exact
    Fractions do, and call into `fractions` not once (every call counted by a profile): its RSI
    bounds are exact Decimal ratios, never a Fraction a bar (O406)."""
    bars, calls = _walk(1200), list[str]()
    want, keys = _decisions(bars, 14), (("stoch_rsi_under", 30), ("stoch_rsi_over", 70))
    blocks = {key: BLOCKS[key[0]].make(n=14, pct=key[1]) for key in keys}

    def count(frame: FrameType, event: str, _: object) -> None:
        """Each profiled event inside `fractions`."""
        if frame.f_code.co_filename == FRACTIONS:
            calls.append(event)

    sys.setprofile(count)
    try:
        got = {key: [block.see(bar, False) for bar in bars] for key, block in blocks.items()}
    finally:
        sys.setprofile(None)
    assert not calls, f"{len(calls)} calls into fractions over 1,200 bars"
    assert got == {key: want[key] for key in blocks}


def test_every_block_s_days_range_is_the_one_in_the_block_base() -> None:
    """A block's days range has one home (A4): each stop's and oscillator's `n` is it."""
    spots = [*WALKED_STOPS.values(), *OSCILLATOR_BLOCKS.values()]
    assert all(s.params["n"] is block_base.DAYS_RANGE for s in spots if "n" in s.params)
