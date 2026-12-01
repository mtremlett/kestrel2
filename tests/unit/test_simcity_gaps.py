"""simcity_gaps: a world's days open away from the close before by the line's own gaps, the
same seed the same gaps, and a gap through a resting stop sells at the open below it."""

from __future__ import annotations

import random
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from test_simcity import MARKET, busy

from desk import book, day, simcity, simcity_checks
from desk.simcity import THROUGH, _through, history
from desk.store import Bar


def test_a_worlds_opens_differ_from_the_prior_closes_by_the_lines_own_gaps_and_by_its_seed() -> (
    None
):
    def gapped(bar: Bar, at: int) -> Bar:  #: opens 1% over the close before it, every other day
        return replace(bar, open=bar.open * Decimal("1.01"), high=bar.high * 2) if at % 2 else bar

    saved = {x: [gapped(b, at) for at, b in enumerate(bars)] for x, bars in MARKET.items()}
    one, same, other = (simcity._market(saved, random.Random(s)) for s in (1, 1, 2))  # noqa: S311
    assert one == same != other, "the same seed did not give the same gaps"
    for line, made in one.items():
        ratios = {b.open / a.close for a, b in zip(made, made[1:], strict=False)}
        assert len(ratios) > 1, "no gap overnight in the world"
        assert max(ratios) < Decimal("1.02") > min(ratios) > Decimal("0.99"), "not the line's own"
        assert history(saved[line]), "no history"
        assert all(b.low <= min(b.open, b.close) <= b.high for b in made)


def test_a_gap_through_a_resting_stop_sells_at_the_open_below_it_and_is_counted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(simcity, "EVENTS", ((THROUGH, _through),))
    night = busy(monkeypatch, tmp_path, (0, 1))
    assert THROUGH in {s for ran in night.census.values() for s in ran}, "no scenario counted"
    assert not [b for b in night.broken if "gap through a stop" in b or "never happened" in b]


def test_a_gap_past_the_stop_is_judged_at_collect_against_the_loss_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(simcity, "EVENTS", ((THROUGH, _through),))
    monkeypatch.setattr(simcity_checks, "BELOW", Decimal("0.2"))  #: a gap far past any limit
    judged = "a gap past the loss limit halts buying as the stop's sale is collected"
    assert not [b for b in busy(monkeypatch, tmp_path / "a", (0, 1)).broken if judged in b]
    for judge in (book, day):  #: nothing, collect or the day's stand-down, judges the gap
        monkeypatch.setattr(judge, "gapped", lambda *_: False)
    night = busy(monkeypatch, tmp_path / "b", (0, 1))
    assert [b for b in night.broken if judged in b], "an unjudged gap was not caught"
