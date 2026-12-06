"""Set POWER: the ladder passes a known edge as often as its pre-registered bars ask; noise not."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from test_lab_ladder import AAPL, NOISE
from test_lab_rung import _walk

from desk.lines import LINES
from desk.store import Bar
from lab import power


def _world() -> power.World:
    """Two lines of a committed walk with no edge of their own, the market a noise line."""
    nvda = next(line for line in LINES if line.symbol == "NVDA")
    book = {
        line: tuple(replace(b, volume=1_000_000) for b in _walk(seed, 0, days=3100))
        for line, seed in ((AAPL, 11), (nvda, 12))
    }
    return power.World(book, lambda _: NOISE, {bar.day: Decimal("0.8") for bar in NOISE})


def test_a_sharpe_one_edge_passes_four_in_five_and_noise_one_in_twenty(tmp_path: Path) -> None:
    """O335, the retail bars pre-registered in DECISIONS: an edge calibrated (never nominal) to
    a pooled after-cost Sharpe of 1.2, realised within 10%, goes forward through every rung on at
    least four seeds in five; the same worlds with no push, each year's days shuffled, on at most
    one in twenty; both rows and the closing SET line, which the ladder's messenger tells, are in
    POWER.jsonl. A Sharpe no push reaches is refused, never judged on the nearest."""
    world = _world()
    edge = power.Control("edge 1.2", 1.2, 0, 5, least=0.8)
    noise = power.Control("noise", None, 0, 20, most=0.05)
    said = power.curve(world, tmp_path, (edge, noise))
    lines = (tmp_path / "ladder" / power.POWER_RECORD).read_text("utf-8").splitlines()
    made, none, ended = (json.loads(line) for line in lines)
    assert abs(made["realised"] / 1.2 - 1) <= power.WITHIN and made["push"] > 0
    assert made["share"] >= 0.8 and none["share"] <= 0.05, said
    assert ended["SET"] == said.splitlines()[-1]
    assert ended["SET"].startswith("SET POWER: 2 controls, 2 of 2 bars met")
    with pytest.raises(power.Uncalibrated):
        power.calibrated(world, 50.0)


def test_a_control_keeps_each_years_moves_and_its_push_lands_only_after_a_held_bar() -> None:
    """Noise is the line's own moves, each kept inside its year (vol kept, the order gone); an
    edge raises only the closes after a bar the rule held, its late copy `lag` bars later."""
    bars = next(iter(_world().book.values()))
    noise = power.planted(bars, 0, 0, 3)
    for year in {bar.day.year for bar in bars[1:]}:

        def moves(line: Sequence[Bar], y: int = year) -> list[Decimal]:
            pairs = zip(line, line[1:], strict=False)
            return sorted(b.close / a.close for a, b in pairs if b.day.year == y)

        kept = zip(moves(noise), moves(bars), strict=True)
        assert all(abs(a - b) < Decimal("0.0001") for a, b in kept)
    assert noise != tuple(bars) and power.planted(bars, 0, 0, 3) == noise
    edge, late = power.planted(bars, 0.01, 0, 3), power.planted(bars, 0.01, 5, 3)
    assert edge[:21] == noise[:21] and edge != noise and late != edge
