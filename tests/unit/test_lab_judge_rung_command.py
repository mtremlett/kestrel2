"""The command rung: the markets with a line the command's two questions refuse are its own."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import pytest

from desk.lines import TAG, Line
from desk.store import Bar
from lab import (
    card_board,
    judge,
    judge_board,
    judge_final,
    judge_results,
    judge_rung,
    judge_rung_alive,
    judge_rung_command,
    judge_strategies,
    judge_told,
)
from lab.judge_holdings import Holdings
from lab.worlds import Plant, make

CONFIRMED = judge_rung_command.confirmed  #: the desk's own record, as shipped
OWN = ("pence", "young", "missing", "adjusted")


def test_a_market_in_pence_young_missing_or_adjusted_is_refused_by_the_command_rung_in_its_own_file(  # noqa: E501 the card names it
    monkeypatch: pytest.MonkeyPatch,
) -> None:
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
        market = make(0, plant)
        closes = np.nan_to_num(np.round(market.prices.T * 100), nan=0.0).astype(np.int64)
        days = tuple(date(2000, 1, 3) + timedelta(days=d) for d in range(len(closes)))
        funds = judge_rung_command.funds_of("held")
        for i, fund in enumerate(funds):  #: the maker's market is true by construction: its moves
            moves = (
                market.prices[i, 1:] / market.prices[i, :-1]
            )  #: a tenth or more go on the record
            big = np.flatnonzero(abs(moves - 1) >= 0.1)
            named = {str(days[t + 1]): float(moves[t]) for t in big}
            monkeypatch.setitem(judge_rung_command.TRUE, fund, named)
        assert own_file.holdings(Holdings("held", closes, days), marks) is passes, plant


def only_ewu(line: Line, bars: list[Bar]) -> list[Bar]:
    """The door of one fund: EWU's bars, and no other fund held, so none went the same way."""
    if line.symbol.removesuffix(TAG) != "EWU":
        raise ValueError(f"{line.symbol} is not held")
    return bars


def test_a_strategys_unexplained_jump_is_named_and_waits_until_its_true_move_is_on_record(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """RB-1061: a fund of the board that falls 49.5% in a night is refused by its own name, its
    prices named as those with dividends added back, the day and both prices beside; put on the
    desk's record as the market's own that day, at that close, it passes; on another day or at
    another close it does not. A jump of ten times in a second fund is named with the first, and the
    board's told words carry each, in full. One before its judged years is refused too."""
    tick = (np.arange(600) + 1) % 2  #: a cent each session, so no made-up fund stands still
    closes = 10_000 + tick[:, None] + np.zeros((1, 10), dtype=np.int64)
    closes[400:, 3] = 5_050 + np.arange(400, 600) % 2
    days = tuple(date(2020, 1, 1) + timedelta(days=d) for d in range(600))
    judge_strategies.register("held", closes, np.zeros_like(closes), days=days)
    h, marks = Holdings("held", closes, days), {"refused": 0.0}
    assert not judge_rung_command.holdings(h, marks)
    (one,) = judge_rung_command.refused(h)
    assert one.line == "EWU-ADJUSTED" and one.why.startswith(f"{days[400]}: 10000.0 to 5050.0, ")
    assert "waits to be checked" in one.why
    assert judge_results.RUNG_FIGURES["command"](h, marks) == (1.0, 0.0)
    assert "dividends added back" in judge_results.RUNG_WORDS["command"]
    prices, at = closes[:, 3], Decimal("50.50")
    ewu = next(f for f in judge_board.funds() if f.symbol == "EWU")
    #: its closes as traded, twice those judged on: dividends paid since have halved the old ones
    traded = [Bar(d, *(Decimal(int(c)) / 50,) * 4, 1) for d, c in zip(days, prices, strict=False)]
    right = [(400, 2 * at, True), (401, 2 * at, False), (400, at / 100, False)]
    wrong = [(400, 2 * at * Decimal(by), False) for by in ("1.98", "1.5", "2.9", "0.5", "1.01")]
    for moved, close, passes in (*right, *wrong):  #: 1.98: the price before the fall
        told = {"EWU": {days[moved]: close}}
        monkeypatch.setattr(judge_rung_command, "confirmed", lambda fund, t=told: t.get(fund, {}))
        judge_rung_command.check(lambda line: only_ewu(line, traded), [ewu])
        assert judge_rung_command.holdings(h, marks) is passes, (moved, close)
    closes[500:, 0] = 100_000 + np.arange(500, 600) % 2
    judge_strategies.register("held", closes, np.zeros_like(closes), days=days)
    both = judge_rung_command.refused(h)
    assert [x.line for x in both] == ["VTI-ADJUSTED", "EWU-ADJUSTED"]
    split = "2-for-1 split nobody recorded, or a true move: it waits to be checked"
    larger = "1-for-10 consolidation nobody recorded, or a true move: it waits to be checked"
    said = judge_told.told(h, None).faults
    assert f"VTI-ADJUSTED: {days[500]}: 10000.0 to 100000.0, a {larger}" in said
    assert f"EWU-ADJUSTED: {days[400]}: 10000.0 to 5050.0, a {split}" in said
    assert "NVDA" not in judge_rung_command.funds_of("held")
    assert date(2004, 8, 6) in CONFIRMED("NVDA") and not CONFIRMED("EWU")


def test_a_jump_or_a_dead_year_before_the_judged_years_is_refused_as_one_inside_them_is() -> None:
    """A fund frozen or split before the year its strategy is judged from was held all the same."""
    days = tuple(date(2015, 1, 1) + timedelta(days=d) for d in range(1200))
    alive = 10_000 + np.arange(1200)[:, None] % 7 + np.zeros((1, 10), dtype=np.int64)
    split, dead = alive.copy(), alive.copy()
    split[:300, 3] *= 2
    dead[100:400, 3] = 10_000
    try:
        for closes, by in ((alive, ""), (split, "command"), (dead, "alive")):
            held = np.full(closes.shape, 1_000, dtype=np.int64)
            judge_strategies.register("held", closes[600:], held[600:], days=days[600:])
            whole = "held" + judge_strategies.ALL_HISTORY
            judge_strategies.register(whole, closes, held, days=days)
            h = Holdings("held", closes[600:], days[600:])
            assert judge_rung_command.holdings(h, {"refused": 0.0}) is (by == "")
            assert judge_rung_alive.holdings(h, {"sessions": 252.0}) is (by != "alive")
    finally:
        judge_strategies.REGISTERED.clear()


def test_a_planted_markets_true_falls_are_excused_by_line_day_and_close_alone() -> None:
    """The maker's own large moves go on the record a real fund's do: without it the market of rare
    losses is refused, and a split planted on another line, on a day of the fall, is still named."""
    for seed in range(5):
        world = make(seed, Plant(None, fault="rare"))
        assert not judge_rung_command.left_out(world)
        bare = replace(world, confirmed=())
        assert judge_rung_command.left_out(bare) == {i for i, _, _ in world.confirmed} != set()
        line, t, _ = world.confirmed[0]
        broken = world.prices.copy()
        broken[line, t:] /= 100
        assert line in judge_rung_command.left_out(replace(world, prices=broken))


def test_a_cards_grid_is_named_by_its_own_funds() -> None:
    """A faithful card's lines are its own, SPY first and cash last, over its whole history too."""
    name = min(card_board.names())
    own = judge_rung_command.funds_of(name)
    assert own[0] == "SPY" and own[-1] == "SHY" and len(set(own)) == len(own)
    assert judge_rung_command.funds_of(name + judge_strategies.ALL_HISTORY) == own
