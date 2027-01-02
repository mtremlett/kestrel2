"""A card that decides from a close is judged at the next open too, the worse kept (RB-1270)."""

from __future__ import annotations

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
    judge_again,
    judge_board,
    judge_counted,
    judge_results,
    judge_trial,
)

FIRST, LAST, RAN = date(2013, 1, 2), date(2025, 11, 13), date(2026, 12, 22)
HEAD = """card = "made-up/{name}.md"
card_sha256 = "abc"
lines = ["SPY"]
fill = "same_close"
prices = "as_traded"
"""
PRICE_RULE = """when = "every_close"
entry = "close_lowest_of"
exit = "close_highest_of"
stop = "no_stop"
filter = "no_filter"
params = { entry = { n = 3 }, exit = { n = 3 } }
[[cases]]
closes = [10, 9, 8, 9, 10, 11]
wants = [0, 0, 1, 0, 0, 0]
"""
CALENDAR_RULE = """when = { window = { anchor = "12-25", from = -3, to = 5 } }
[[cases]]
from = "2026-12-01"
to = "2027-01-29"
trades = ["2026-12-22", "2027-01-04"]
"""
ROWS = {"g1": PRICE_RULE, "g2": PRICE_RULE, "g3": CALENDAR_RULE}
AT_BOTH = "judged at its own close and at the next open, the worse kept"


class Prices:
    """A made-up store whose fund falls back by the next close after it runs, each day's whole move
    made overnight: what is bought at the close that gives the sign gains, and at the next open the
    gain is already gone. Its dividend twin is the same, and cash earns a little."""

    def __init__(self) -> None:
        days = venues.sessions("US", FIRST, LAST)
        gone, line = 0.0, np.zeros(len(days))
        for n, shock in enumerate(np.random.default_rng(1).normal(0.0, 0.017, len(days))):
            gone = 0.72 * gone + shock
            line[n] = 100 * np.exp(gone + 0.0001 * n)
        cash = 80 * np.exp(np.arange(len(days)) * 0.0001)
        self.held: dict[str, list[Bar]] = {}
        for fund, prices in (("SPY", line), ("SHY", cash)):
            cents = [Decimal(str(round(float(p), 2))) for p in prices]
            bars = [Bar(d, c, c, c, c, 1000) for d, c in zip(days, cents, strict=True)]
            self.held[fund] = self.held[fund + TAG] = bars

    def __call__(self, line: Line) -> Sequence[Bar]:
        if line.symbol not in self.held:
            raise ValueError(f"{line.symbol} is not held")
        return self.held[line.symbol]

    traded = __call__


@pytest.fixture
def _cards(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Three made-up cards, confirmed and frozen as they stand: a price rule, the same rule listed
    as its author's own way of trading, and a rule of the calendar."""
    cards = tmp_path / "cards"
    cards.mkdir()
    for module in (card_rows, card_freeze):
        monkeypatch.setattr(module, "CARDS", cards)
    monkeypatch.setattr(card_freeze, "FROZEN_ROWS", tmp_path / "rows.txt")
    monkeypatch.setattr(judge_board, "_up", lambda: judge_board.BOARD_RUNGS)
    for name, rule in ROWS.items():
        (cards / f"{name}.toml").write_text(HEAD.format(name=name) + rule, encoding="utf-8")
    marks = "".join(f'{name} = "{card_freeze.mark(name)}"\n' for name in ROWS)
    read = "".join(f'{name} = "abc"\n' for name in ROWS)
    card_freeze.FROZEN_ROWS.write_text(f"[rows]\n{marks}[confirmed]\n{read}", encoding="utf-8")
    listed = tmp_path / "at_close.toml"
    listed.write_text(
        '[g2]\ncard_sha256 = "abc"\nsays = "he buys on the close"\n'
        '[g1]\ncard_sha256 = "another card"\nsays = "read on a card changed since"\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(judge_again, "AT_ITS_CLOSE", listed, raising=False)


@pytest.mark.usefixtures("_cards")
def test_a_card_whose_gain_is_only_at_its_own_close_is_answered_at_the_next_open(
    tmp_path: Path,
) -> None:
    """The board's own command. The price rule is good at the close it decides on and worthless at
    the next open: the worse answer is the one told and kept, and it is on no paper. The same rule
    whose author trades that close, by a list that names his words and the very card, and a rule
    that knew its days beforehand are answered at their own close alone, as today."""
    judge_counted.keep(tmp_path, judge_counted.mark(), {}, (), datetime(2026, 12, 22, tzinfo=UTC))
    prices = Prices()
    said = {name: judge_board.command(prices, RAN, only=name, keep=tmp_path)[0] for name in ROWS}
    kept = {name: row["verdict"] for name, row in judge_results.newest(tmp_path).items()}
    assert kept["g2"] in ("paper trial", "passed"), said["g2"]
    assert kept["g1"] == "refused", "an edge nobody could have traded was not refused"
    assert AT_BOTH in said["g1"], said["g1"]
    assert AT_BOTH not in said["g2"] and AT_BOTH not in said["g3"]
    assert "g1" not in judge_trial.on_trial(tmp_path)
