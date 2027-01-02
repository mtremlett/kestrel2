"""One call of the grind reads each line's prices once."""

from collections import Counter
from collections.abc import Sequence
from pathlib import Path

import pytest
from test_strategy import _walk

from desk.lines import Line
from desk.store import Bar
from lab import history_bars, universe

RANGES = {"ema_cross": ((5, 21), (9, 21)), "roc": ((10, 0), (20, 0))}


def test_one_call_reads_each_lines_prices_once_however_many_families_it_walks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RB-829: two families over lines read each line's prices once, a line the store lacks too;
    past the bars a call may keep, a line is read again and searched the same."""
    from lab import grind

    lines, walk = grind.order(universe.UNIVERSE[:4])[:3], _walk(3, 400)
    reads: Counter[str] = Counter()

    def bars_of(line: Line) -> Sequence[Bar]:
        reads[line.symbol] += 1
        if line == lines[2]:
            raise history_bars.NeverHeld("none")
        return walk

    said = grind.walk(RANGES, lines, bars_of, tmp_path, 100).splitlines()
    assert reads == Counter({line.symbol: 1 for line in lines}), reads
    assert all("the store holds no daily bars" in one for one in said[:2]), said
    monkeypatch.setattr(grind, "KEPT_BARS", len(walk))  # room for one line only
    reads.clear()
    said = grind.walk(RANGES, lines[:2], bars_of, tmp_path, 100).splitlines()
    assert said[1].startswith("roc: 2 of 2 lines done, 4 settings tried"), said
    assert reads == Counter({lines[0].symbol: 1, lines[1].symbol: 2}), reads
