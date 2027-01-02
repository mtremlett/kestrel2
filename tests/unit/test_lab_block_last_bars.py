"""The one piece that keeps a strategy's last bars, so its own file holds only its question."""

import inspect
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from desk.store import Bar
from lab import blocks, card_freeze

ROWS = {  #: a row, its buy and its sale, and their numbers
    "g3323": ("short_middles_over_long", "short_middles_under_long", (2, 3)),
    "RP109": ("short_average_under_long", "short_average_back_to_long", (2, 3)),
    "g723": ("close_near_year_high", "close_far_under_year_high", (3, 10)),
    "g1968-SPY": ("average_clear_over_average", "average_clear_under_average", (2, 3, 5)),
}
WANTS = {  #: the days each fires on closes of 100, 100, 100, 130, 100, 70 and 70
    "g3323": ([4, 5], [6, 7]),
    "RP109": ([6, 7], [3, 4, 5]),
    "g723": ([3, 4], [5, 6, 7]),
    "g1968-SPY": ([], [6, 7]),
}


def _fires(name: str, given: tuple[int, ...]) -> list[int]:
    """The days, the first being 1, on which the part of the one list fires."""
    spot = blocks.BLOCKS[name]
    block = spot.make(**dict(zip(spot.params, given, strict=True)))
    closes = map(Decimal, (100, 100, 100, 130, 100, 70, 70))
    bars = [Bar(date(2018, 1, 1) + timedelta(n), c, c, c, c, 1000) for n, c in enumerate(closes)]
    return [n for n, bar in enumerate(bars, 1) if block.see(bar, False)]


def test_four_strategies_keep_their_bars_in_one_shared_piece_and_answer_as_before() -> None:
    """Same days as before, each freeze mark holds both files, and the lab is shorter."""
    for row, (buy, sale, given) in ROWS.items():
        assert (_fires(buy, given), _fires(sale, given)) == WANTS[row], row
    lab = Path(inspect.getfile(blocks)).parent
    homes = ("awesome", "averages_apart", "near_high", "weekly_band")
    own = [lab / f"block_own_{name}.py" for name in homes]
    for row, home in zip(ROWS, own, strict=True):
        held = {path.name for path in card_freeze.held(row)}
        assert {"block_last_bars.py", home.name} <= held, f"{row}: keeps its bars by itself"
    lines = [len(path.read_text(encoding="utf-8").splitlines()) for path in own]
    assert max(lines) <= 32, f"a strategy's own file is still long: {lines}"
    shared = len((lab / "block_last_bars.py").read_text(encoding="utf-8").splitlines())
    assert sum(lines) + shared < 154, "the lab is no shorter than the 154 lines it had"
