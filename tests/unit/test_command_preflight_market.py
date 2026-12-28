"""The morning check's prices, asked of each market that trades today."""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import date
from pathlib import Path

import pytest
import test_command as tc

from desk import halt, keeper
from desk.lines import Line
from desk.store import Bar


@pytest.mark.parametrize(("late", "named"), [("LSE", "London"), ("US", "New York")])
def test_the_morning_check_names_a_market_with_no_line_to_trade(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, late: str, named: str
) -> None:
    """One market's prices are not readied, the other's are: the prices are not ready, the market
    that can trade nothing is named, and on paper no halt is called for it."""
    tc._world(monkeypatch)

    def saved(
        _home: Path, day: date, lines: Sequence[Line]
    ) -> tuple[dict[Line, tuple[Bar, ...]], frozenset[str]]:
        if any(line.venue == late for line in lines):
            raise keeper.Stale(f"no {late} bars before {day} are held", (day,))
        return {line: (tc._flat(tc.FRI, "50"),) for line in lines}, frozenset()

    monkeypatch.setattr(keeper, "saved", saved)
    tc._run(tmp_path, tc.MON, "--preflight", **tc.KEYS)
    kept = json.loads((tmp_path / "desk" / "preflight.json").read_text(encoding="utf-8"))
    (prices,) = (c for c in kept["checks"] if c["name"] == "prices")
    assert not prices["ready"] and named in prices["reason"], prices
    assert not halt.in_force(tmp_path / "desk")
