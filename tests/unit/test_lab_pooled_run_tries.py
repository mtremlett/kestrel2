"""The pooled run's luck mark: every family of one run is marked by the whole run's tries."""

import numpy as np
import pytest

from lab import cell, judge_tries, pooled_run, pooled_search, pooled_sets
from lab.presets import STOP_BLOCKS

START = None  # the first day is never read: the lines are made-up and empty


def test_every_family_of_one_run_is_marked_by_all_the_runs_tries(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Two made-up families of three and five written settings: each is marked by 8 settings
    times the stops, the count of the run's families added together, and each says so."""
    written = {"alpha": 3, "beta": 5}
    monkeypatch.setattr(cell, "FAMILIES", dict.fromkeys(written))
    monkeypatch.setattr(
        pooled_sets, "chosen", lambda family: tuple(f"s{n}" for n in range(written[family]))
    )
    days = np.array([[0.01, 0.02, -0.01, 0.03], [0.00, 0.02, 0.01, 0.02], [0.02, -0.01, 0.01, 0.0]])
    monkeypatch.setattr(pooled_run, "books", lambda *_: {"k": days})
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
