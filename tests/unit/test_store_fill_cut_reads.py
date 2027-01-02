"""A store read cut inside a page, a roll or the missing dailies does not end the batch."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from test_store_fill import NIGHT, OLD, TR, R, Rig, W, line

from desk import backfill, bars, store_fill
from desk.bars_parts import StoreWait

#: the read cut: (the reader, the line whose read is cut, cut every time or once)
CUTS = {
    "a page's held moments": ("timed", TR, False),
    "a page's vouching": ("daily", TR, False),
    "a roll": ("daily", W, True),
    "the missing dailies": ("fill", R, True),
}


def _cutting(state: dict[str, Any], real: Any, of: Any, cut_line: Any, every: bool) -> Any:
    """The read `real`, which raises StoreWait while `state` is on for the line `of` names."""

    def read(*args: Any, **kwargs: Any) -> Any:
        if state["on"] and of(args) == cut_line:
            state["made"] += 1
            state["on"] = every
            raise StoreWait("a read did not end within its time")
        return real(*args, **kwargs)

    return read


def _plant(cut: str, rig: Rig, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """The two daily lines owed a walk, the broker and archive silent, and the cut read planted;
    returns the cut's state."""
    reader, cut_line, every = CUTS[cut]
    monkeypatch.setattr(store_fill, "firsts", lambda _home: {})
    rig.plant()
    behind, other = NIGHT.date() - timedelta(1), line("ZZZ")
    rig.lines[("US", "ZZZ")] = other
    for one in (R, other):
        rig.put(rig.long, "daily", one, behind)
    monkeypatch.setattr(backfill, "_broker", lambda _home, _now: None)
    monkeypatch.setattr(backfill, "_archive", None)
    state: dict[str, Any] = {"on": True, "made": 0}
    walked = _cutting(state, lambda *_: (["one"], []), lambda args: args[1][0][0], cut_line, every)
    monkeypatch.setattr(backfill, "fill", walked)
    if reader != "fill":
        real = getattr(bars, reader)
        monkeypatch.setattr(
            bars, reader, _cutting(state, real, lambda args: args[1], cut_line, every)
        )
    return state


def _first_pass(cut: str, rig: Rig, told: str, state: dict[str, Any]) -> None:
    """What a pass cut by a read must keep and say."""
    cut_line = CUTS[cut][1]
    name = f"{cut_line.venue}/{cut_line.symbol}"
    behind = NIGHT.date() - timedelta(1)
    assert state["made"], f"{cut}: the read was never made"
    assert "FAULT" in told and name in told, f"{cut}: the line is not named: {told}"
    assert rig.rows and rig.rows[-1]["bars"] > 0, f"{cut}: what landed is not in the record"
    assert rig.notes()["daily"]["US/ZZZ/daily"], f"{cut}: the other line's walk is not kept"
    if cut.startswith("a page"):
        for path in (rig.long, rig.hot):
            assert rig.newest(path, "30m", TR) == (int(OLD.timestamp()), 1), "cut page written"
    if cut == "a roll":
        assert rig.newest(rig.long, "1wk", W)[1] == 0, "the cut roll is left owed"
    if cut == "the missing dailies":
        kept = rig.notes()["daily"].get(f"{name}/daily", {"upto": f"{behind}"})
        assert kept["upto"] == f"{behind}", "the walk mark moved past a day not asked"


@pytest.mark.parametrize("cut", CUTS)
def test_store_fill_outlives_a_read_cut_inside_a_page_a_roll_or_the_dailies(
    cut: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = Rig(tmp_path)
    state = _plant(cut, rig, monkeypatch)
    try:
        told = rig.run()
    except StoreWait as lost:
        pytest.fail(f"{cut}: the whole batch is lost to one cut read: {lost}")
    _first_pass(cut, rig, told, state)
    state["on"] = False
    rig.run()
    if cut.startswith("a page"):
        assert (TR.symbol, "30m") in rig.asked, "the cut page is not asked again"
    if cut == "a roll":
        assert rig.newest(rig.long, "1wk", W)[1] > 0, "the owed roll is not built"
