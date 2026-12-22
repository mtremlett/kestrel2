"""PLUMB 10c: one strategy is answered within two minutes of a fresh start, however much waits."""

from __future__ import annotations

import time
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest

from desk.lines import TAG
from desk.store import Bar
from lab import history_bars, judge, judge_kept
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


def test_the_boards_command_reads_a_sealed_door_and_opens_the_last_year_by_the_one_way_past_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Any name is judged with its last year shut; asked to open it, the board goes to the one
    function that writes it down first, and says its refusal."""
    asked_for: list[dict[str, object]] = []
    monkeypatch.setattr(history_bars, "reader", lambda _home, **how: asked_for.append(how))
    for asked in ([], ["g1"]):
        jb._door(tmp_path, asked)
    assert asked_for == [{"sealed": True}] * 2
    for asked in (["--open-last-year", "g1"], ["--open-last-year"]):
        with pytest.raises(jb.Refused, match="the last year stays sealed"):
            jb._door(tmp_path, asked)
    assert not list(tmp_path.rglob("*.json"))
