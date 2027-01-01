"""A strategy on prices a data rung refuses is given no verdict, paper included (RB-1270)."""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest

from desk import venues
from desk.lines import TAG, Line
from desk.store import Bar
from lab import (
    card_freeze,
    card_rows,
    judge,
    judge_board,
    judge_counted,
    judge_power,
    judge_rates,
    judge_results,
    judge_rung_alive,
    judge_trial,
)
from lab.judge_final import VERDICTS, Said, Verdict, final

FIRST, LAST, RAN = date(2013, 1, 2), date(2025, 11, 13), date(2026, 12, 22)
ROW = """card = "reversal/made-up.md"
card_sha256 = "abc"
lines = ["SPY"]
when = "every_close"
fill = "next_open"
prices = "as_traded"
entry = "close_lowest_of"
exit = "close_highest_of"
stop = "no_stop"
filter = "no_filter"
params = { entry = { n = 3 }, exit = { n = 3 } }
[[cases]]
closes = [10, 9, 8, 9, 10, 11]
wants = [0, 0, 1, 0, 0, 0]
"""
#: what was done to the made-up prices, and the rung that is there to see it
DAMAGE = {"a split nobody mended": "command", "a price that stuck": "alive", "a lost end": "span"}


class Prices:
    """A made-up store: one fund that falls back after it runs, its dividend twin the same, and
    cash that earns a little each day; `damage`, one fault put into the fund's prices."""

    def __init__(self, damage: str = "") -> None:
        days = venues.sessions("US", FIRST, LAST)
        gone, line = 0.0, np.zeros(len(days))
        for n, shock in enumerate(np.random.default_rng(1).normal(0.0, 0.025, len(days))):
            gone = 0.77 * gone + float(np.clip(shock, -0.05, 0.05))
            line[n] = 100 * np.exp(gone + 0.0001 * n)
        moved = np.abs(np.diff(np.log(line), prepend=0.0))
        at = next(n for n in range(len(days) // 2, len(days)) if moved[n] < 0.003)
        if damage == "a split nobody mended":
            line[at:] /= 2
        if damage == "a price that stuck":
            line[at : at + 300] = line[at]
        cash = 80 * np.exp(np.arange(len(days)) * 0.0001)
        self.held: dict[str, list[Bar]] = {}
        for fund, prices in (("SPY", line), ("SHY", cash)):
            cents = [Decimal(str(round(float(p), 2))) for p in prices]
            bars = [Bar(d, c, c, c, c, 1000) for d, c in zip(days, cents, strict=True)]
            bars = bars[:-30] if damage == "a lost end" else bars
            self.held[fund] = self.held[fund + TAG] = bars

    def __call__(self, line: Line) -> Sequence[Bar]:
        if line.symbol not in self.held:
            raise ValueError(f"{line.symbol} is not held")
        return self.held[line.symbol]

    traded = __call__


@pytest.fixture
def _card(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The made-up card's row, confirmed and frozen as it stands, and a board of proved rungs."""
    cards = tmp_path / "cards"
    cards.mkdir()
    for module in (card_rows, card_freeze):
        monkeypatch.setattr(module, "CARDS", cards)
    monkeypatch.setattr(card_freeze, "FROZEN_ROWS", tmp_path / "rows.txt")
    monkeypatch.setattr(judge_board, "_up", lambda: judge_board.BOARD_RUNGS)
    (cards / "g1.toml").write_text(ROW, encoding="utf-8")
    frozen = f'[rows]\ng1 = "{card_freeze.mark("g1")}"\n[confirmed]\ng1 = "abc"\n'
    card_freeze.FROZEN_ROWS.write_text(frozen, encoding="utf-8")


@pytest.mark.usefixtures("_card")
def test_a_strategy_on_prices_a_data_rung_refuses_has_no_verdict_and_no_paper(
    tmp_path: Path,
) -> None:
    """The board's own command, its answers kept: on whole prices the made-up card is on paper. On
    the same prices with one fault in them, the rung that sees it refuses, and no verdict is given
    or kept: the card is on paper no more, and its row names the rung."""
    judge_counted.keep(tmp_path, judge_counted.mark(), {}, (), datetime(2026, 12, 22, tzinfo=UTC))
    whole = judge_board.command(Prices(), RAN, only="g1", keep=tmp_path)[0]
    assert judge_trial.on_trial(tmp_path) == ("g1",), whole
    for fault, rung in DAMAGE.items():
        damaged = judge_board.command(Prices(fault), RAN, only="g1", keep=tmp_path)[0]
        kept = judge_results.newest(tmp_path)["g1"]
        assert kept["rungs"][rung][0] is False, damaged
        assert kept["verdict"] == "unproven", f"{fault}: {rung} refused, and still a verdict"
        last = json.loads((tmp_path / VERDICTS).read_text(encoding="utf-8").splitlines()[-1])
        assert last["verdict"] == "unproven"
        assert judge_trial.on_trial(tmp_path) == (), f"{fault}: paper on prices the ladder refused"
        end = damaged.partition(judge_board.FINAL)[2]
        assert end.startswith(judge_board.UNPROVEN) and rung in end, damaged


def test_an_answer_on_refused_prices_opens_no_door_in_any_count() -> None:
    """Every count of paper trial or better leaves it out, and the board keeps it at once, though
    other rungs are still to come: an older paper trial never outlives it."""
    got = final(("alive",), {"alive": Said(False)})
    assert judge.counts((got,)) == (0, 0, 1)
    books = {"none": (got,) * judge_rates.PER_KIND}
    assert judge_rates.missed(books, {"none": ((0, 0), (0, 0))}) == []
    asked = judge_power.Asked(got.verdict.name, got.refused, False, 1.0, None)
    assert judge_power.reaches(asked, judge_power.Marks(True, None, None)) == (False, False)
    cells = {"alive": judge_board.Cell(False, RAN)}
    closes = np.zeros((1, 1), dtype=np.int64)
    row = judge_board.answered("g1", (judge_rung_alive.ALIVE,), cells, closes, (RAN,))
    assert row.final is not None and row.final.verdict is Verdict.UNPROVEN and row.to_come
