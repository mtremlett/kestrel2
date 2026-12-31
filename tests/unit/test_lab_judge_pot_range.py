"""The gain expected of the pot over the sixty sessions, worked out from its own days (RB-1156)."""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from datetime import date
from pathlib import Path

import numpy as np
import pytest

from lab import feasibility, judge_pot

DAY = date(2027, 1, 4)
SESSIONS = 60


def _file(folder: Path, name: str, days: Sequence[float], costs: int = 1) -> str:
    """A pot of one book, as its file of books says it."""
    said = {"insample": len(days) // 2, "market": [0.0] * len(days), "times_true_costs": costs}
    file = folder / f"{name}-{costs}.json"
    file.write_text(json.dumps(said | {"books": {name: list(days)}}), encoding="utf-8")
    return str(file)


def _asked(file: str, env: dict[str, str]) -> int:
    """The command's answer to `range <file>`."""
    try:
        return judge_pot.command(["range", file], env)
    except FileNotFoundError as unread:
        raise AssertionError(f"the pot's command does not know the word range: {unread}") from None


def _ends(said: str) -> tuple[str, str]:
    """The low and the high, read from the very command that writes them down."""
    found = re.search(r"python -m lab\.feasibility range (-?\d+\.\d\d) (-?\d+\.\d\d)\s", said)
    assert found, f"no command to write the range with: {said!r}"
    return found[1], found[2]


def test_the_range_told_is_where_95_in_100_redrawn_sixty_sessions_end(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Days up and down by turns end every redrawn sixty at one known gain; days drawn by chance
    end them 1.96 of their own swing either side of it; the range told is the one written."""
    home = tmp_path / "data"
    env = {"KESTREL2_DATA": str(home)}
    up, down = 0.012, -0.010  #: a mean of 0.001 a day, halved as the pot's own redraws halve it
    turns = _file(tmp_path, "balanced", [up, down] * 500)
    assert _asked(turns, env) == 2, "no list is frozen"
    judge_pot.freeze(home, ["balanced"], DAY)
    kept = {p.name: p.read_bytes() for p in (home / "judge").iterdir()}
    capsys.readouterr()

    assert _asked(turns, env) == 0
    known = (((1 + up - 0.0005) * (1 + down - 0.0005)) ** (SESSIONS // 2) - 1) * 100
    assert [float(end) for end in _ends(capsys.readouterr().out)] == pytest.approx(
        [known, known], abs=0.006
    )
    chance = np.random.default_rng(6).normal(0.0, 0.006, 4000)
    chance -= chance.mean()
    assert _asked(_file(tmp_path, "balanced", chance.tolist()), env) == 0
    low, high = _ends(capsys.readouterr().out)
    wide = 2 * 1.96 * float(chance.std()) * SESSIONS**0.5 * 100
    assert float(high) - float(low) == pytest.approx(wide, rel=0.12)
    assert float(low) < 0 < float(high)
    assert {p.name: p.read_bytes() for p in (home / "judge").iterdir()} == kept, "told only"

    dear, other = _file(tmp_path, "balanced", chance.tolist(), 2), _file(tmp_path, "x", [up, down])
    for refused, where, why in (
        (dear, env, "times_true_costs 2"),
        (other, env, "not the list frozen"),
        (turns, {}, "no data home"),
        (_file(tmp_path, "balanced", [up, down] * (SESSIONS - 1)), env, "59 later days"),
    ):
        assert _asked(refused, where) == 2, why
        told = capsys.readouterr()
        assert why in told.err and not told.out
    feasibility.write_range(home, low, high, DAY)
    row = json.loads((home / "judge" / "pot_range.json").read_text(encoding="utf-8"))
    assert (row["low_percent"], row["high_percent"]) == (low, high)
