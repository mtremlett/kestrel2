"""The command rung: the markets with a line the command's two questions refuse are its own."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pytest

from lab import (
    card_board,
    judge,
    judge_final,
    judge_results,
    judge_rung,
    judge_rung_command,
    judge_strategies,
)
from lab.judge_holdings import Holdings
from lab.worlds import Plant, make

CONFIRMED = judge_rung_command.confirmed  #: the desk's own record, as shipped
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


def test_a_strategys_unexplained_jump_is_named_and_waits_until_its_true_move_is_on_record(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """RB-1061: a fund of the board that falls 49.5% in a night is refused by its own name, its
    prices named as those with dividends added back, the day and both prices beside; put on the
    desk's record as the market's own that day it passes, on another day it does not. A jump of ten
    times in a second fund is named with the first. The board's told words carry each."""
    closes = np.full((600, 10), 10_000, dtype=np.int64)
    closes[400:, 3] = 5_050
    days = tuple(date(2020, 1, 1) + timedelta(days=d) for d in range(600))
    h, marks = Holdings("held", closes, days), {"refused": 0.0}
    assert not judge_rung_command.holdings(h, marks)
    (one,) = judge_rung_command.refused(h)
    assert one.line == "EWU-ADJUSTED" and one.why.startswith(f"{days[400]}: 10000.0 to 5050.0, ")
    assert "waits to be checked" in one.why
    assert judge_results.RUNG_FIGURES["command"](h, marks) == (1.0, 0.0)
    assert "dividends added back" in judge_results.RUNG_WORDS["command"]
    for moved, passes in ((days[400], True), (days[401], False)):
        told = {"EWU": frozenset({moved})}
        monkeypatch.setattr(
            judge_rung_command, "confirmed", lambda fund, t=told: t.get(fund, frozenset())
        )
        assert judge_rung_command.holdings(h, marks) is passes, moved
    closes[500:, 0] = 100_000
    assert [x.line for x in judge_rung_command.refused(h)] == ["VTI-ADJUSTED", "EWU-ADJUSTED"]
    assert "NVDA" not in judge_rung_command.funds_of("held")
    assert date(2004, 8, 6) in CONFIRMED("NVDA") and not CONFIRMED("EWU")


def test_a_cards_grid_is_named_by_its_own_funds() -> None:
    """A faithful card's lines are its own, SPY first and cash last, over its whole history too."""
    name = min(card_board.names())
    own = judge_rung_command.funds_of(name)
    assert own[0] == "SPY" and own[-1] == "SHY" and len(set(own)) == len(own)
    assert judge_rung_command.funds_of(name + judge_strategies.ALL_HISTORY) == own
