"""A search's finds: a plateau's centre that earns again on later years, never a lone spike."""

from __future__ import annotations

import pytest
from test_lab_plateau import FAIL, PASS, PEAK, SEVEN, _AnyRule, _none, _square, _surface

from lab import cell, grid_finds
from lab.grid_finds import Kind
from lab.plateau import Setting


@pytest.fixture(autouse=True)
def _a_rule_at_every_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cell, "STRATEGIES", _AnyRule())


def _spike(setting: Setting) -> str:
    """One setting far better than any, every setting beside it failing: the shape luck makes."""
    return PEAK if setting == (60, 60) else FAIL


def test_a_find_is_a_plateau_centre_that_earns_on_later_years_and_a_short_span_is_a_lead() -> None:
    grid = (SEVEN, SEVEN)
    broad, later = _surface(_square, *grid), _surface(PASS, *grid)
    found = grid_finds.judge(grid, broad, later, "daily")
    assert (found.kind, found.setting) == (Kind.FIND, (30, 30)), found
    assert grid_finds.judge(grid, broad, later, "1h").kind is Kind.FIND
    for short in ("five-minute", "15m", "30m"):
        assert grid_finds.judge(grid, broad, later, short).kind is Kind.LEAD, short
    assert grid_finds.judge(grid, _surface(_spike, *grid), later, "daily").kind is Kind.REFUSED
    failed = _surface(FAIL, *grid)
    thin = {setting: _none(str(setting)) for setting in later}
    for unseen in (failed, thin, {}):
        refused = grid_finds.judge(grid, broad, unseen, "daily")
        assert refused.kind is Kind.REFUSED and refused.reason, refused
    with pytest.raises(ValueError, match="3m"):
        grid_finds.judge(grid, broad, later, "3m")


def test_a_plateau_on_each_longer_time_frame_the_search_walks_is_a_find() -> None:
    """RB-829: his two-hour, four-hour and weekly bars are longer than the hour, so a plateau that
    earns on later years is a find on each; a frame shorter than the hour stays a lead."""
    grid = (SEVEN, SEVEN)
    broad, later = _surface(_square, *grid), _surface(PASS, *grid)
    for longer in ("2h", "4h", "1wk"):
        found = grid_finds.judge(grid, broad, later, longer)
        assert (found.kind, found.setting) == (Kind.FIND, (30, 30)), longer
    assert grid_finds.judge(grid, broad, later, "10m").kind is Kind.LEAD
