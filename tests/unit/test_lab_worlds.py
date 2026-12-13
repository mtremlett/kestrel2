"""The planted worlds (LAD-01): a seed makes one world to the last price, and over 200 seeds each
plant's Sharpe, link to the market and swings come back as planted, by plain arithmetic."""

from dataclasses import replace

import numpy as np
import pytest

from lab import worlds
from lab.worlds import PLANTS, Plant, faults, world

SEEDS = range(200)
BY_NAME = {p.name: p for p in PLANTS}


@pytest.fixture(scope="module")
def batches() -> dict[str, list[worlds.World]]:
    """Each plant's 200 worlds, made once."""
    return {p.name: [world(s, p) for s in SEEDS] for p in PLANTS}


def test_a_seed_makes_the_same_world_to_the_last_price_and_a_new_seed_another() -> None:
    """Ten lines, twenty years, the 2008 and 2020 falls in the market, and nothing else drifts."""
    made, again = world(7, BY_NAME["edge_1.0"]), world(7, BY_NAME["edge_1.0"])
    assert worlds.bars(made) == worlds.bars(again) and len(made.returns) == worlds.LINES
    assert len(made.days) == worlds.PER_YEAR * worlds.YEARS
    assert world(8, BY_NAME["edge_1.0"]).returns[3, 9] != made.returns[3, 9]
    index = np.cumprod(1 + made.market)
    for first, last, fall in worlds.FALLS:
        span = [i for i, d in enumerate(made.days) if first <= d <= last]
        assert index[span[-1]] / index[span[0] - 1] < 1 - fall + 0.1


def test_over_200_seeds_every_plant_comes_back_as_planted(batches: dict) -> None:  # type: ignore[type-arg]
    """Alpha's yearly Sharpe, line 0's beta and the market's swings, the mean of 200 worlds."""
    assert {p.name: faults(batches[p.name], p) for p in PLANTS} == {p.name: [] for p in PLANTS}
    ahead = batches["ahead"]
    peeked = np.mean(
        [worlds._yearly(np.append(w.held[1:], 0) * (w.returns[0] - 0.3 * w.market)) for w in ahead]
    )
    assert 0.8 < peeked < 1.2  #: seen the session before, the pay is there; it cannot be had
    copies = batches["copies"][0]
    assert (copies.returns == copies.returns[0]).all() and not copies.held.all()


def test_a_world_planted_wrong_on_purpose_is_caught(batches: dict) -> None:  # type: ignore[type-arg]
    """Worlds made at a Sharpe of 0.4 claimed as 1.0, a beta of 0.3 as 1.0."""
    weak = faults(batches["edge_0.4"], BY_NAME["edge_1.0"])
    assert [f.split(":")[0] for f in weak] == ["sharpe"]
    assert [
        f.split(":")[0] for f in faults(batches["none"], replace(BY_NAME["none"], beta=1.0))
    ] == ["beta"]


def test_each_flaw_is_in_its_line_and_no_other(batches: dict) -> None:  # type: ignore[type-arg]
    """A pence day, a 70% fall, a young line, holes and a dead line, each in one named line."""
    held = {
        name: worlds.bars(batches[name][0]) for name in ("pence", "fall", "young", "gaps", "dead")
    }
    full = len(batches["none"][0].days)
    assert (
        held["pence"]["W1"][worlds.PENCE_DAY].close
        > 50 * held["pence"]["W1"][worlds.PENCE_DAY - 1].close
    )
    assert min(b.close for b in held["fall"]["W2"]) < 0.4 * 100
    assert [len(held[n][f"W{i}"]) for n, i in (("young", 3), ("gaps", 4), ("dead", 5))] == [
        worlds.YOUNG,
        full - worlds.GAP_SPAN,
        full - 3 * worlds.PER_YEAR,
    ]
    assert all(
        len(line) == full
        for n, one in held.items()
        for k, line in one.items()
        if (n, k) not in (("young", "W3"), ("gaps", "W4"), ("dead", "W5"))
    )
    assert Plant("x", 0.0).passes is False
