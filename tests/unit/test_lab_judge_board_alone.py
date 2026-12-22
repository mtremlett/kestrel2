"""PLUMB 10c: one strategy is answered within two minutes of a fresh start, however much waits."""

from __future__ import annotations

import runpy
import sys
import time
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest

from desk.lines import TAG
from desk.store import Bar
from lab import history_bars, judge, judge_kept, judge_trial
from lab import judge_board as jb
from lab.judge_kept import Store
from lab.judge_strategies import THE_FOUR

RUN = date(2026, 12, 14)
YEARS = 20
DAYS = [
    d for d in (date(2006, 12, 1) + timedelta(n) for n in range(365 * YEARS)) if d.weekday() < 5
]
OTHERS = 30  #: lines on file beside the board's ten funds, never read for one strategy
OLD = 10_000  #: old answers on file from other strategies and other prices


def test_one_strategy_on_forty_lines_of_twenty_years_is_answered_within_two_minutes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """PF77 a good answer on one strategy waited for every other: forty lines of twenty years are
    on file, and a fresh start of the board answers one strategy by name inside two minutes,
    reading only its own ten funds.
    PF78 every old answer was read at each start and filled the PC's memory: with ten thousand
    old answers on file, a fresh start opens only the pieces its own answer needs."""
    rng = np.random.default_rng(11)
    funds = [ln.symbol + TAG for ln in jb.funds()]
    names = funds + [f"OTHER{n}{TAG}" for n in range(OTHERS)]
    bars = {
        s: [
            Bar(d, *(Decimal(f"{x:.2f}"),) * 4, 0)
            for d, x in zip(
                DAYS, 100 * np.exp(np.cumsum(rng.normal(3e-4, 0.01, len(DAYS)))), strict=True
            )
        ]
        for s in names
    }
    asked: list[str] = []

    def door(line: object) -> list[Bar]:
        asked.append(line.symbol)  # type: ignore[attr-defined]
        return bars[line.symbol]  # type: ignore[attr-defined]

    store = Store(tmp_path)
    for n in range(OLD):
        store.keep({"strategy": f"old{n}", "rung": "costs"}, lambda: b"1")
    one = next(iter(THE_FOUR))
    with monkeypatch.context() as earlier:  # its planted proofs, minutes long, are stood in for:
        earlier.setattr(judge, "standing", lambda rungs, _columns: rungs)  # none is proved again
        every = jb.command(door, RUN, store=store)  # all four strategies' answers are now on file
    jb._up.cache_clear()  # a fresh start: a new process remembers nothing
    asked.clear()
    opened: list[str] = []
    real = judge_kept._opened

    def spied(name: str, blob: bytes) -> bytes | None:
        opened.append(name)
        return real(name, blob)

    monkeypatch.setattr(judge_kept, "_opened", spied)
    began = time.perf_counter()  # clock: the limit the card sets
    again = jb.command(door, RUN, store=store, only=one)
    took = time.perf_counter() - began  # clock: the limit the card sets
    assert again == (every[0], every[-1]), "its row and holding's, as the earlier start had them"
    assert sorted(asked) == sorted(funds), "only the strategy's own ten funds are read"
    needed = 2 * len(jb.BOARD_RUNGS)  # each rung's proof and this strategy's answer to it, no more
    assert len(opened) == needed, f"a fresh start opened {len(opened)} kept pieces, not {needed}"
    assert took < 120, f"one strategy took {took:.0f}s from a fresh start, over two minutes"


def test_the_last_year_is_opened_for_the_one_name_judged_and_for_no_other(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Any name is judged with its last year shut. Asked to open it, the command goes to the one
    function that writes it down first, for the very name it then judges: opened for one and
    judging another would spend the first one's only look on the second."""
    how: list[dict[str, object]] = []
    monkeypatch.setattr(history_bars, "reader", lambda _home, **given: how.append(given))
    for asked, name in (([], None), (["g1"], "g1")):
        assert jb._asked_for(asked) == (name, False)
        jb._door(tmp_path, name, opened=False)
    assert how == [{"sealed": True}] * 2
    opened: list[str] = []
    monkeypatch.setattr(judge_trial, "open_last_year", lambda _data, name, _at: opened.append(name))
    only, look = jb._asked_for(["--open-last-year", "g1"])
    jb._door(tmp_path, only, look)
    assert only == "g1" and opened == ["g1"]
    for wrong in (
        ["--open-last-year", "g1", "g2"],
        ["--open-last-year"],
        ["g1", "g2"],
        ["g1", "--open-last-year"],
        ["--open-last-year", "--open-last-year"],
    ):
        with pytest.raises(jb.Refused, match="one name at a time"):
            jb._asked_for(wrong)
    assert opened == ["g1"]


def test_a_year_not_earned_stays_sealed_and_says_so(tmp_path: Path) -> None:
    """The board says the refusal of the one way past the seal, and nothing is written."""
    with pytest.raises(jb.Refused, match="the last year stays sealed: g1"):
        jb._door(tmp_path, "g1", opened=True)
    assert not list(tmp_path.rglob("*.json"))


def test_the_command_told_two_names_opens_no_last_year_at_all(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The command itself, run as typed: it stops before either name's one look is spent."""
    opened: list[str] = []
    monkeypatch.setattr(judge_trial, "open_last_year", lambda _data, name, _at: opened.append(name))
    monkeypatch.setenv("KESTREL2_DATA", str(tmp_path))
    monkeypatch.setattr(sys, "argv", ["judge_board", "--open-last-year", "g1", "g2"])
    monkeypatch.delitem(sys.modules, "lab.judge_board")
    with pytest.raises(SystemExit) as ended:
        runpy.run_module("lab.judge_board", run_name="__main__")
    assert not opened, f"the last year was opened for {opened}"
    assert "one name at a time" in str(ended.value)
