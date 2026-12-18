"""The monitor's one deadline (pattern 24): a step cut short is named red with the lines left."""

from __future__ import annotations

from pathlib import Path

import test_quality as tq

from desk import bars, quality
from desk.lines import LINES
from desk.store import Refused


def test_a_monitor_past_its_limit_cuts_a_step_part_way_and_reads_red_naming_the_lines_left(
    tmp_path: Path,
) -> None:
    path = tq.seeded(tmp_path, set())
    spent = [0.0]

    def slow(_line: object, _span: object) -> Refused:
        spent[0] += 10.0  # one pull outlasts the whole limit
        return Refused("slow")

    pair = [tq.SPY, next(line for line in LINES if line.symbol != "SPY")]
    said = quality.monitor(
        path,
        pair,
        tq.refuse,
        tq.refuse,
        tq.NOW,
        [(bars.Source.IBKR, slow)],
        limit=5.0,
        clock=lambda: spent[0],
    )
    assert said.startswith("quality: RED, ")
    assert f"step not reached: fill cells: {pair[1].symbol}" in said
