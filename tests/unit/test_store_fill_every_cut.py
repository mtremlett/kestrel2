"""Every store step of a fill batch, cut at its time in either way, is named and owed still."""

from __future__ import annotations

from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from test_store_fill import NIGHT, OLD, TR, R, Rig, W, line

from desk import backfill, bars, history_write, store_fill
from desk.bars_parts import StoreWait
from desk.spans import Timed

#: the step cut: (the line it is cut for, whether every time); a new store step joins here
STEPS = {
    "held moments": (TR, False),
    "vouching": (TR, False),
    "page write": (TR, False),
    "archive write": (TR, False),
    "roll": (W, True),
    "missing dailies": (R, True),
}
PAGES = ("held moments", "vouching", "page write", "archive write")


def _cutting(state: dict[str, Any], real: Any, of: Any) -> Any:
    """The step `real`, which runs out of time while `state` is on for the line `of` names."""

    def step(*args: Any, **kwargs: Any) -> Any:
        if state["on"] and of(args) == state["line"]:
            state["made"] += 1
            state["on"] = state["every"]
            raise state["error"]("a store step did not end within its time")
        return real(*args, **kwargs)

    return step


def _walked(*_: Any) -> tuple[list[str], list[str]]:
    return ["one"], []


def _archived(args: Any) -> Any:
    """The line of an archive's write: the round it opens is the backfill's."""
    return TR if args[1] is bars.Source.BACKFILL else None


def _plant(step: str, state: dict[str, Any], rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    """Two daily lines owed a walk, the broker and archive silent, and the cut step planted."""
    monkeypatch.setattr(store_fill, "firsts", lambda _home: {})
    rig.plant()
    behind, other = NIGHT.date() - timedelta(1), line("ZZZ")
    rig.lines[("US", "ZZZ")] = other
    for one in (R, other):
        rig.put(rig.long, "daily", one, behind)
    monkeypatch.setattr(backfill, "_broker", lambda _home, _now: None)
    monkeypatch.setattr(backfill, "_archive", None)
    walk: Any = _walked
    if step == "missing dailies":
        walk = _cutting(state, walk, lambda args: args[1][0][0])
    monkeypatch.setattr(backfill, "fill", walk)
    if step in ("held moments", "vouching"):
        reader = "timed" if step == "held moments" else "daily"
        monkeypatch.setattr(bars, reader, _cutting(state, getattr(bars, reader), lambda a: a[1]))
    if step == "roll":
        roll = _cutting(state, history_write.roll, lambda a: a[1])
        monkeypatch.setattr(history_write, "roll", roll)
    if step == "page write":
        made = history_write.keeper

        def keeper(path: Path, units: Any) -> Any:
            return _cutting(state, made(path, units), lambda a: a[0])

        monkeypatch.setattr(history_write, "keeper", keeper)
    if step == "archive write":  # the broker gives the line nothing, the archive one bar
        start = datetime.combine(NIGHT.date(), time(9), UTC)
        price = Decimal(100)
        bar = Timed("30m", start, price, price, price, price, 5)
        rig.empty = {TR.symbol}
        rig.archive = lambda ln, sp: (bar,) if (ln, sp) == (TR, "30m") else ()
        monkeypatch.setattr(bars, "writing", _cutting(state, bars.writing, _archived))


def _kept(step: str, rig: Rig, told: str) -> None:
    """What the cut pass must say, keep and leave owed."""
    cut_line = STEPS[step][0]
    name = f"{cut_line.venue}/{cut_line.symbol}"
    assert "FAULT" in told and name in told, f"{step}: the line is not named: {told}"
    assert rig.notes()["daily"]["US/ZZZ/daily"], f"{step}: the other line's walk is not kept"
    if step in ("held moments", "vouching", "page write"):
        assert rig.rows[-1]["bars"] > 0, f"{step}: what landed is lost"
        why = [row["why"] for row in rig.notes()["refused"].values()]
        assert not any("writer refused" in w for w in why), f"{step}: a cut is refused: {why}"
        for path in (rig.long, rig.hot):
            assert rig.newest(path, "30m", TR) == (int(OLD.timestamp()), 1), "cut page written"
    if step == "roll":
        assert rig.newest(rig.long, "1wk", W)[1] == 0, "the cut roll is not left owed"
    if step == "missing dailies":
        behind = f"{NIGHT.date() - timedelta(1)}"
        walked = rig.notes()["daily"].get(f"{name}/daily", {"upto": behind})
        assert walked["upto"] == behind, "the walk mark moved past a day not asked"


@pytest.mark.parametrize("error", [StoreWait, TimeoutError])
@pytest.mark.parametrize("step", STEPS)
def test_every_store_step_cut_either_way_is_named_and_asked_again(
    step: str, error: type[Exception], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = Rig(tmp_path)
    cut_line, every = STEPS[step]
    state: dict[str, Any] = {"on": True, "made": 0, "line": cut_line, "every": every}
    state["error"] = error
    _plant(step, state, rig, monkeypatch)
    try:
        told = rig.run()
    except error as lost:
        pytest.fail(f"{step}: the whole batch is lost to one cut step: {lost}")
    assert state["made"], f"{step}: the step was never made"
    _kept(step, rig, told)
    state["on"] = False
    rig.asked.clear()
    rig.run()
    if step in PAGES:
        assert (TR.symbol, "30m") in rig.asked, f"{step}: the cut page is not asked again"
    if step == "roll":
        assert rig.newest(rig.long, "1wk", W)[1] > 0, "the owed roll is not built"
