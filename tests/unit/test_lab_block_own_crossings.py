"""Kaufman's crossings in one file: the six copies of one rule gone, and every row as it was."""

from datetime import date, timedelta
from decimal import Decimal
from importlib import import_module
from pathlib import Path
from random import Random

from desk.store import Bar
from lab import blocks, card_rows

LAB = Path(card_rows.__file__).parent
COPIES = ("average_cross", "qstick", "trix", "vigor", "volume_macd", "forecast")
LINES = 231  #: 120 under the 351 the six files held on 2 Jan 2027
#: days held of a made-up walk, and the sum of their numbers, read with the six files in place
HELD = {
    "kaufman_golden_cross": (382, 407665),
    "kaufman_qstick_cross": (741, 565784),
    "kaufman_residual_cross": (739, 553666),
    "kaufman_rvi_signal_cross": (728, 551398),
    "kaufman_trix_signal": (708, 538561),
    "kaufman_two_ma_cross": (556, 482160),
    "kaufman_vwmacd": (756, 576014),
}


def _walk() -> list[Bar]:
    """Fifteen hundred made-up days, the same on every machine."""
    dice, close = Random(7), 200  # noqa: S311 - made-up prices
    bars: list[Bar] = []
    for n in range(1500):
        opened = close + dice.randint(-2, 2)
        close = max(50, opened + dice.randint(-4, 4))
        high, low = max(opened, close) + dice.randint(0, 2), min(opened, close) - dice.randint(0, 2)
        day, volume = date(2018, 1, 1) + timedelta(n), dice.randint(1, 9) * 100
        bars.append(Bar(day, Decimal(opened), Decimal(high), Decimal(low), Decimal(close), volume))
    return bars


def test_the_six_copies_of_the_crossing_rule_are_one_file_and_every_row_holds_the_same_days() -> (
    None
):
    """One rule says every crossing, in fewer lines, and no row buys or sells on another day."""
    left = [name for name in COPIES if (LAB / f"block_own_{name}.py").exists()]
    assert not left, f"the one crossing rule is still written out again in {left}"
    parts = import_module("lab.block_own_crossings").CROSSING_BLOCKS
    assert len(parts) == 12
    assert all(blocks.BLOCKS[name] is spot for name, spot in parts.items())
    written = (LAB / "block_own_crossings.py").read_text(encoding="utf-8").splitlines()
    assert len(written) <= LINES
    bars = _walk()
    days = tuple(bar.day for bar in bars)
    for name, known in HELD.items():
        row = card_rows.one(name)
        wants = row.asked([bars] * len(row.lines), days)[:, 0]
        held = [n for n, want in enumerate(wants, 1) if want]
        assert (len(held), sum(held)) == known, name
