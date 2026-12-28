"""The door of the frozen strategy list: a rule is a file, judged by name on the sessions' days."""

from __future__ import annotations

import hashlib
import importlib
import sys
from collections.abc import Callable, Iterator, Sequence
from datetime import date
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest

import lab
from desk import venues
from desk.lines import TAG, Line
from desk.store import Bar
from lab import judge_board as jb
from lab import (
    judge_catalogue,
    judge_catalogue_tries,
    judge_counted,
    judge_rung_walk,
    judge_strategies,
    judge_tries,
    search_door,
    search_sums,
)
from lab.judge_holdings import Holdings
from lab.judge_strategies import KINDS, Grid

RAN = date(2026, 12, 14)
NINE = (
    "bonds agree",
    "canary",
    "chosen mix",
    "dual bonds",
    "mix control",
    "permanent trend",
    "risk trend",
    "trend speeds",
    "winter",
)
DAYS = venues.sessions("US", date(2015, 1, 2), date(2022, 3, 16))  #: over seven years, mid-month
HALF = """
import numpy as np
def decide(closes, days):
    shares = np.zeros(closes.shape)
    shares[:, 0] = 0.5
    return shares
"""
#: a month-end rule: at each month's end, all of the fund the month's number names
TURNS = """
import numpy as np
from lab.search_sums import monthly
def decide(closes, days):
    return monthly(days, 0, lambda day: np.eye(10)[days[day].month % 9])
"""
SLOW = """
import numpy as np
def decide(closes, days):
    shares = np.zeros(closes.shape)
    shares[NEEDS:, 0] = 1
    return shares
"""
Plant = Callable[..., None]


@pytest.fixture
def plant(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Plant]:
    """Writes a made-up rule beside the real ones, frozen unless told otherwise."""
    monkeypatch.setattr(lab, "__path__", [*lab.__path__, str(tmp_path)])
    monkeypatch.setattr(search_door, "FROZEN_CODE", tmp_path / "search_registered.toml")
    planted: list[str] = []

    def write(name: str, code: str, frozen: bool = True) -> None:
        stem = f"search_rule_{name.replace(' ', '_')}"
        (tmp_path / f"{stem}.py").write_text(f'"""{name}"""\n{code}', encoding="utf-8")
        importlib.invalidate_caches()
        planted.append(stem)
        if frozen:
            with search_door.FROZEN_CODE.open("a", encoding="utf-8") as out:
                out.write(f'{"" if out.tell() else "[code]" + chr(10)}"{name}" = ')
                out.write(f'"{search_door.code_mark(name)}"\n')

    yield write
    for stem in planted:
        sys.modules.pop(f"lab.{stem}", None)
        if hasattr(lab, stem):
            delattr(lab, stem)
    judge_strategies.REGISTERED.clear()


@pytest.fixture(scope="module")
def closes() -> Grid:
    """Ten funds' closes, whole pence, wandering, one with a true rise."""
    steps = np.random.default_rng(5).normal(0.0002, 0.01, (len(DAYS), KINDS))
    steps[:, 1] += 0.0006
    return np.asarray(np.round(1e5 * np.exp(np.cumsum(steps, axis=0))), dtype=np.int64)


def _by_hand() -> Grid:
    """What `TURNS` decides, from the calendar alone: a month's fund from its last session on."""
    grid, fund = np.zeros((len(DAYS), KINDS), dtype=np.int64), None
    after = (*DAYS[1:], date(2022, 3, 17))
    for n, (day, following) in enumerate(zip(DAYS, after, strict=True)):
        fund = day.month % 9 if following.month != day.month else fund
        if fund is not None:
            grid[n, fund] = 10_000
    return grid


def test_a_planted_rule_gives_the_same_row_as_the_same_grid_made_by_hand(
    plant: Plant, closes: Grid, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Through the board's own command and every rung: "half in fund one", and a month-end rule
    whose hand-made grid follows the calendar, each give the hand-made grid's row to the letter."""
    monkeypatch.setattr(jb, "_up", lambda: jb.BOARD_RUNGS)
    monkeypatch.setattr(judge_counted, "standing", lambda _: judge_counted.Standing("c" * 64))
    held = {
        line.symbol + TAG: [
            Bar(d, *(Decimal(int(c)) / 100,) * 4, 0)
            for d, c in zip(DAYS, closes[:, i], strict=True)
        ]
        for i, line in enumerate(jb.funds())
    }

    def door(line: Line) -> Sequence[Bar]:
        return held[line.symbol]

    half = np.zeros(closes.shape, dtype=np.int64)
    half[:, 0] = 5_000
    plant("half", HALF)
    plant("month turns", TURNS)
    by_hand = "index pullback"  #: a rule of no other setting on file, its grid handed over
    #: and its fill: a list's rule trades at the close, not at a row's next open (RB-480)
    monkeypatch.setattr(judge_catalogue, "trades", lambda *_: (None, ""))
    for name, grid in (("half", half), ("month turns", _by_hand())):
        row = jb.command(door, RAN, only=name)
        monkeypatch.setattr(  #: decided again on its first days, it gives the grid's
            judge_catalogue, "decided", lambda _, funds, grid=grid: grid[: len(funds[0])]
        )
        assert row == tuple(r.replace(by_hand, name) for r in jb.command(door, RAN, only=by_hand))
        assert row[0].startswith(name) and "; luck" in row[0] and len(row) == 2


def test_a_month_end_rule_keeps_the_calendars_month_ends_wherever_it_is_asked(
    plant: Plant, closes: Grid
) -> None:
    """The trap: a rung hands over no days, and the walk asks year by year on closes stopping
    mid-month. Each still reads the decisions made on the sessions' own days, a day late."""
    plant("month turns", TURNS)
    made, hand = search_door.decided("month turns", closes, DAYS), _by_hand()
    assert np.array_equal(made, hand)
    judge_strategies.register("month turns", closes, made)
    late = np.vstack([np.zeros((1, KINDS), dtype=np.int64), hand[:-1]])
    assert np.array_equal(Holdings("month turns", closes, DAYS).held(), late)
    for years in range(5, len(DAYS) // 252 + 1):  #: the walk's own cuts, none a month's end
        stop = years * 252
        assert np.array_equal(judge_strategies.held("month turns", closes[:stop]), late[:stop])
        cut = search_door.decided("month turns", closes[:stop], DAYS[:stop])
        assert np.array_equal(cut, made[:stop])
    figure, *_ = judge_rung_walk.read(Holdings("month turns", closes, DAYS), {"mark": 3.16})
    judge_strategies.register("by hand", closes, hand)
    assert figure == judge_rung_walk.read(Holdings("by hand", closes, DAYS), {"mark": 3.16})[0]
    assert figure is not None


def test_a_rule_not_written_not_frozen_altered_or_too_slow_is_refused_by_name(
    plant: Plant, closes: Grid, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each refused with its reason, and one needing exactly 252 daily changes taken; days that
    are not the closes' own, and a rule placing over the whole account, are faults by name."""

    def refused(name: str, why: str) -> None:
        with pytest.raises(judge_catalogue.Unfed, match=f"{name} is refused: .*{why}"):
            search_door.decided(name, closes, DAYS)

    plant("stub", "")
    refused("stub", "not written")
    plant("loose", HALF, frozen=False)
    refused("loose", "not frozen")
    plant("half", HALF)
    assert search_door.decided("half", closes, DAYS)[-1, 0] == 5_000
    shared = tmp_path / "sums.py"
    shared.write_text("changed", encoding="utf-8")
    with monkeypatch.context() as changed:
        changed.setattr(search_sums, "__file__", str(shared))
        refused("half", "changed since it was frozen")
    (tmp_path / "search_rule_half.py").write_text(HALF.replace("0.5", "0.6"), encoding="utf-8")
    refused("half", "changed since it was frozen")
    plant("in time", SLOW.replace("NEEDS", "252"))
    assert search_door.decided("in time", closes, DAYS)[252, 0] == 10_000
    plant("slow", SLOW.replace("NEEDS", "253"))
    refused("slow", "more than 252 daily changes")
    with pytest.raises(ValueError, match="in time: needs the sessions' own days"):
        search_door.decided("in time", closes, DAYS[:-1])
    plant("too much", HALF.replace("0.5", "1.1"))
    with pytest.raises(ValueError, match="too much: places 110"):
        search_door.decided("too much", closes, DAYS)


def test_the_nine_names_are_found_counted_as_tries_and_each_waits_or_keeps_the_contract(
    closes: Grid,
) -> None:
    """The nine are found by their files and counted, run or not; the board takes each name. Each
    one written places no more than the whole account, holds in time, and no later day changes an
    earlier answer, data stopping mid-month or on a month's end."""
    assert search_door.names() == NINE
    tried = {t.rule for t in judge_catalogue_tries.tried()}
    assert set(NINE) <= tried and not set(NINE) & set(jb.askable())
    assert judge_tries.mark(len(tried)) > judge_tries.mark(len(tried) - 9)
    short = slice(0, 700)
    for name in NINE:
        with pytest.raises(jb.Refused, match="not held"):  #: taken by name, stopped at the prices
            jb.command(lambda _: [], RAN, only=name)
        if search_door.refusal(name) == "it is not written yet":
            continue
        whole = search_door._asked(name, closes[short], DAYS[short])
        assert not search_door._slow(name), name
        for stop in (300, DAYS.index(date(2016, 9, 30)) + 1, 555, 699):
            cut = search_door._asked(name, closes[:stop], DAYS[:stop])
            assert np.array_equal(cut, whole[:stop]), (name, stop)


#: the four's holdings on whole-number closes, as read on main before the door (729590b0);
#: the trend blend's re-read once it sized each kind by its own risk (RB-741, #8301)
AS_BEFORE = {
    "trend blend": "1f402a8bcd31054c",
    "dual momentum": "5574cd5c0c701a05",
    "asset-class ranking": "8410643eb236f4b2",
    "ten-month average": "70e9819bee06ca25",
}


def test_the_boards_four_hold_exactly_what_they_held_before_the_door() -> None:
    """Asked as every rung asks them, with no days; their month-end form is another card."""
    steps = np.random.default_rng(9).integers(-90, 100, (900, KINDS))
    closes = np.asarray(20_000 + np.cumsum(steps, axis=0), dtype=np.int64)
    days = DAYS[:900]
    for name in judge_strategies.THE_FOUR:
        held = Holdings(name, closes, days).held()
        assert hashlib.sha256(held.astype("<i8").tobytes()).hexdigest()[:16] == AS_BEFORE[name]
