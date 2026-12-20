"""The command rung: the markets with a line the command's two questions refuse are its own."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np

from lab import judge, judge_final, judge_rung
from lab.judge_holdings import Holdings
from lab.worlds import Plant, make

OWN = ("pence", "young", "missing", "adjusted")


def test_a_market_in_pence_young_missing_or_adjusted_is_refused_by_the_command_rung_in_its_own_file() -> (  # noqa: E501 the card names it
    None
):
    """The command rung, in a file of its own, owns the markets with a line in pence, too young,
    missing or on adjusted prices and refuses each on five seeds of five, on the door's board and
    through the final answer, handed the market as the command mends it; it stands among the placed
    rungs and passes a true edge and every other planted market at its frozen rate. A strategy's own
    holdings with such a line are refused by it too."""
    placed = {p.rung.name: p for p in judge_rung.discover()}
    assert "command" in placed, "no command rung in a place of its own"
    command = placed["command"]
    assert command.owns == {w: "command" for w in OWN} and command.rung.asked is None
    assert command.rung in judge.WRITTEN and not judge.faults(
        command.rung, (command.rung.marks, command.answers)
    )
    tally = judge.board((command.rung,), seeds=5)["command"]
    assert tally["edge-1.0"] == (5, 5)
    for world in OWN:
        assert tally[world] == (5, 5), (world, tally[world])
        for seed in range(5):  #: the final answer's path: the market as the command hands it
            said = judge_final.through(
                judge.market(seed, Plant(None, fault=world)), (command.rung,), 0
            )
            assert said["command"] == judge_final.Said(False), (world, seed)
    for world, (right, tried) in tally.items():
        assert right >= int(command.answers[world].rate * tried), (world, right)
    said = judge_final.through(judge.market(0, Plant(1.0)), judge.WRITTEN, 0)
    assert said["command"].passed
    marks = dict(command.rung.marks)
    files = judge_rung.modules()
    (own_file,) = [f for f in files if f.__name__ == "lab.judge_rung_command"]
    held = [(Plant(None, fault=f), False) for f in OWN[:3]] + [(Plant(1.0), True)]
    for plant, passes in held:  #: a strategy's own closes: adjusted is never offered there
        prices = make(0, plant).prices
        closes = np.nan_to_num(np.round(prices.T * 100), nan=0.0).astype(np.int64)
        days = tuple(date(2000, 1, 3) + timedelta(days=d) for d in range(len(closes)))
        assert own_file.holdings(Holdings("held", closes, days), marks) is passes, plant
