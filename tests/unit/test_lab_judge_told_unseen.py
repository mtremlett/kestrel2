"""An answer whose row names no last day its author saw says it holds no unseen evidence."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest

from desk import venues
from desk.lines import TAG, Line
from desk.store import Bar
from lab import card_freeze, card_rows, judge_board

FIRST, LAST, RAN = date(2003, 1, 2), date(2012, 12, 31), date(2026, 12, 22)
NONE_SEEN = "no unseen evidence: its row does not say the last day its author saw"
ROW = """card = "reversal/made-up.md"
card_sha256 = "abc"
lines = ["SPY"]
when = "every_close"
fill = "same_close"
prices = "as_traded"
entry = "close_lowest_of"
exit = "close_highest_of"
stop = "no_stop"
filter = "no_filter"
params = {{ entry = {{ n = 3 }}, exit = {{ n = 3 }} }}
{more}
[[cases]]
closes = [10, 9, 8, 9, 10, 11]
wants = [0, 0, 1, 0, 0, 0]
"""


class Prices:
    """A made-up store: one fund on a wave, its dividend twin the same, and cash that stands."""

    def __init__(self) -> None:
        days = venues.sessions("US", FIRST, LAST)
        wave = 100 + 10 * np.sin(np.arange(len(days)) / 4)
        self.held: dict[str, list[Bar]] = {}
        for fund, line in (("SPY", wave), ("SHY", np.full(len(days), 80.0))):
            cents = [Decimal(str(round(float(p), 2))) for p in line]
            bars = [Bar(d, c, c, c, c, 1000) for d, c in zip(days, cents, strict=True)]
            self.held[fund] = self.held[fund + TAG] = bars

    def __call__(self, line: Line) -> Sequence[Bar]:
        if line.symbol not in self.held:
            raise ValueError(f"{line.symbol} is not held")
        return self.held[line.symbol]

    traded = __call__


def _row(cards: Path, more: str) -> None:
    """The made-up card's row, confirmed and frozen as it stands."""
    (cards / "g1.toml").write_text(ROW.format(more=more), encoding="utf-8")
    frozen = f'[rows]\ng1 = "{card_freeze.mark("g1")}"\n[confirmed]\ng1 = "abc"\n'
    card_freeze.FROZEN_ROWS.write_text(frozen, encoding="utf-8")


def test_an_answer_whose_row_names_no_last_day_seen_says_it_has_no_unseen_evidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The board's own command on one made-up card, twice: its row silent, the answer says there is
    no unseen evidence; its row naming the day it is judged from, the answer tells the gain since
    and says no such thing. The final answer's words are the board's own in both."""
    for module in (card_rows, card_freeze):
        monkeypatch.setattr(module, "CARDS", tmp_path)
    (tmp_path / "frozen").mkdir()
    monkeypatch.setattr(card_freeze, "FROZEN_ROWS", tmp_path / "frozen" / "rows.txt")
    monkeypatch.setattr(judge_board, "_up", lambda: judge_board.BOARD_RUNGS)
    prices = Prices()
    _row(tmp_path, "")
    silent = judge_board.command(prices, RAN, only="g1")[0]
    _row(tmp_path, 'judged_from = "2008-01-02"')
    dated = judge_board.command(prices, RAN, only="g1")[0]
    for row in (silent, dated):
        assert judge_board.FINAL in row, row
    assert "a year, before" in dated and NONE_SEEN not in dated
    assert NONE_SEEN in silent
