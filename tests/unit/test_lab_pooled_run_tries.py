"""The pooled run's luck mark: every family of one run is marked by the whole run's tries."""

import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from lab import cell, judge_tries, pooled_run, pooled_search, pooled_sets
from lab.presets import STOP_BLOCKS

START = None  # the first day is never read: the lines are made-up and empty


def _made_up(monkeypatch: pytest.MonkeyPatch) -> dict[str, int]:
    """Two made-up families of three and five written settings, each book the same."""
    written = {"alpha": 3, "beta": 5}
    monkeypatch.setattr(cell, "FAMILIES", dict.fromkeys(written))
    monkeypatch.setattr(
        pooled_sets, "chosen", lambda family: tuple(f"s{n}" for n in range(written[family]))
    )
    days = np.array([[0.01, 0.02, -0.01, 0.03], [0.00, 0.02, 0.01, 0.02], [0.02, -0.01, 0.01, 0.0]])
    monkeypatch.setattr(pooled_run, "books", lambda *_: {"k": days})
    return written


def test_every_family_of_one_run_is_marked_by_all_the_runs_tries(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Two made-up families of three and five written settings: each is marked by 8 settings
    times the stops, the count of the run's families added together, and each says so."""
    written = _made_up(monkeypatch)
    marked: list[pooled_search.Pooled] = []
    total = (written["alpha"] + written["beta"]) * len(STOP_BLOCKS)
    said = pooled_run.every(
        (), lambda _: (), START, ("alpha", "beta"), lambda _f, got: marked.append(got)
    )
    assert [got.tries for got in marked] == [total, total]
    assert [got.mark for got in marked] == [judge_tries.mark(total)] * 2
    assert f"{total} tries in all" in said
    assert said.count(f"{total} tries, luck mark") == 2
    alone = pooled_run.over("alpha", (), lambda _: (), START)
    assert f"{written['alpha'] * len(STOP_BLOCKS)} tries" in alone


def _unread(_: Any) -> Any:
    raise AssertionError("a kept line was asked again, yet a price was read")


def test_a_family_asked_alone_after_the_run_of_all_says_the_line_kept_under_the_larger_count(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    written = _made_up(monkeypatch)
    keep = (tmp_path / "kept.json", "funds")
    total = sum(written.values()) * len(STOP_BLOCKS)
    pooled_run.every((), _unread, START, ("alpha", "beta"), keep=keep)
    alone = pooled_run.over("alpha", (object(),), _unread, START, keep=keep)  # type: ignore[arg-type]
    assert f"{total} tries, luck mark" in alone and alone.endswith("(read before)")


def test_a_line_kept_before_the_count_was_in_its_name_counts_as_the_familys_own(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    written = _made_up(monkeypatch)
    keep = (tmp_path / "kept.json", "funds")
    old = f"funds | alpha | {pooled_sets.chosen('alpha')}"
    keep[0].write_text(json.dumps({old: "the old line"}), encoding="utf-8")
    alone = pooled_run.over("alpha", (object(),), _unread, START, keep=keep)  # type: ignore[arg-type]
    assert alone == "the old line (read before)"
    total = sum(written.values()) * len(STOP_BLOCKS)
    wider = pooled_run.over("alpha", (), _unread, START, keep=keep, of=total)
    assert f"{total} tries" in wider and "read before" not in wider
