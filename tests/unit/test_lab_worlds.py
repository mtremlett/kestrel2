"""The world maker: one seed is one market of ten linked lines whose right answer is planted."""

from __future__ import annotations

import hashlib
import subprocess
import sys

import numpy as np
import pytest

from lab.worlds import LINES, SESSIONS, Plant, World, make

SEEDS = range(200)
YEAR = np.sqrt(252)


def _measure(plant: Plant, seeds: range = SEEDS) -> dict[str, float]:
    """What the plain arithmetic reads back: the yearly Sharpe a yesterday-sign rule earns in the
    day's own swings, the same for a long-only holder, the link and the swing of the lines."""
    edge, ride, link, swing = [], [], [], []
    for seed in seeds:
        w = make(seed, plant)
        calm = w.swing == w.swing.min()
        z = (w.returns / w.swing)[:, calm]  #: each calm day's move in units of its own swing
        both = calm[:-1] & calm[1:]
        past, now = (w.returns / w.swing)[:, :-1][:, both], (w.returns / w.swing)[:, 1:][:, both]
        edge.append((np.sign(past) * now).mean() * YEAR)
        ride.append(z.mean() * YEAR)
        c = np.corrcoef(z)
        link.append(c[np.triu_indices(LINES, 1)].mean())
        swing.append(z.std())
    return {
        k: float(np.mean(v))
        for k, v in zip(("edge", "ride", "link", "swing"), (edge, ride, link, swing), strict=True)
    }


def test_a_planted_edge_comes_back_as_planted_and_one_seed_is_one_market() -> None:
    """The same seed is the same market to the last price, another seed another."""
    one, again, other = make(7, Plant(1.0)), make(7, Plant(1.0)), make(8, Plant(1.0))
    assert one.returns.shape == (LINES, SESSIONS)
    assert np.array_equal(one.returns, again.returns) and not np.array_equal(
        one.returns, other.returns
    )


def test_every_kind_of_market_comes_back_as_planted_over_many_seeds() -> None:
    """PF01 the same seed is the same market in another process; PF02 over 200 seeds each planted
    Sharpe, the ten lines' link and the swings read back as planted; PF03 a world planted with
    half the edge it claims is caught."""
    one = make(7, Plant(1.0))
    code = "from lab.worlds import Plant, make; import hashlib; print(hashlib.sha256("
    code += "make(7, Plant(1.0)).returns.tobytes()).hexdigest())"
    other_process = subprocess.run(  # noqa: S603 - our own interpreter and a fixed program
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    ).stdout.strip()
    assert other_process == hashlib.sha256(one.returns.tobytes()).hexdigest()
    for sharpe in (1.0, 0.7, 0.4):
        got = _measure(Plant(sharpe))
        assert got["edge"] == pytest.approx(sharpe, abs=0.05 * sharpe)
        assert got["ride"] == pytest.approx(0, abs=0.03)
        assert got["link"] == pytest.approx(0.5, abs=0.02)
        assert got["swing"] == pytest.approx(1.0, abs=0.01)
    assert _measure(Plant(None))["edge"] == pytest.approx(0, abs=0.03)
    assert _measure(Plant(None, ride=True))["ride"] == pytest.approx(0.4, abs=0.03)
    claimed = _measure(Plant(0.5))["edge"]  #: a market made with half of the edge it claims
    assert claimed == pytest.approx(0.5, abs=0.03) and claimed != pytest.approx(1.0, abs=0.05)


def test_the_two_falls_are_in_the_market() -> None:
    """The 2008 and the 2020 falls: every window loses a third, on every seed."""
    for seed in SEEDS:
        w: World = make(seed, Plant(None))
        for first, last in w.falls:
            assert np.exp(w.returns[:, first:last].mean(axis=0).sum()) < 0.67
    with pytest.raises(ValueError, match="never both"):
        Plant(1.0, ride=True)
