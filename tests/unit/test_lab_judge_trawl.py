"""Each winner of the wide search is judged by the new ladder at its own luck mark."""

import json
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from desk.lines import Line
from desk.store import Bar
from lab import (
    cell,
    judge_board_crash,
    judge_book,
    judge_final,
    judge_luck,
    judge_trawl,
    judge_tries,
)
from lab.judge_trawl import Winner

TRIES = 100_000


def test_each_trawl_winner_is_judged_by_the_new_ladder_at_the_mark_its_own_tries_set(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    row: dict[str, object] = dict(line="ISF.LSE", row="breakout", rule="breakout_20_10")
    row |= dict(setting=["20", "10"], depth=1, trials=TRIES, chance=0.99, yearly=1.5)
    row |= dict(worst_in=None, worst_out=None)
    (tmp_path / "trawl-winners.json").write_text(json.dumps({"winners": [row]}), encoding="utf-8")
    marks: list[float] = []
    read = judge_luck.read

    def spy(*args: Any) -> Any:
        marks.append(args[3])
        return read(*args)

    monkeypatch.setattr(judge_luck, "read", spy)
    market = judge_final.crashed(3, 0.0, judge_final.SHORT_YEARS)
    got = judge_trawl.judged(tmp_path, lambda _: market)
    bar = judge_tries.mark(TRIES)
    assert bar > judge_tries.FLOOR_MARK and marks[0] == bar and set(marks) <= {bar, 3.16}
    assert [(g.line, g.mark, g.final.verdict) for g in got] == [
        (
            "ISF.LSE",
            bar,
            judge_final.Verdict.REFUSED,
        )  #: it gains, but no better than holding (O734)
    ]


def test_a_missing_board_is_refused_by_name_never_read_as_no_winners(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="no trawl-winners.json"):
        judge_trawl.winners(tmp_path)


def test_a_trawl_winners_book_is_its_own_rule_on_its_own_lines_stored_prices() -> None:
    """The winner's line is read once through the price door, held on the days its own rule holds
    it, paid for at the book's costs, and set beside every named crash of those sessions."""
    days = [d for d in (date(2006, 1, 2) + timedelta(n) for n in range(5800)) if d.weekday() < 5]
    closes = [100 + 20 * np.sin(n / 40) + n / 100 for n in range(len(days))]
    bars = [Bar(d, *(Decimal(f"{c:.2f}"),) * 4, 1000) for d, c in zip(days, closes, strict=True)]
    rule = "breakout_20_10"
    won = Winner("ISF.LSE", "breakout", rule, ("20", "10"), 1, 100, 0.99, 1.5, None, None)
    asked: list[Line] = []

    def door(line: Line) -> list[Bar]:
        asked.append(line)
        return bars

    market, crashes = judge_trawl.stored(door)(won)
    assert [(line.symbol, line.venue) for line in asked] == [("ISF", "LSE")]
    assert market.closes[:, 0].tolist() == [int(b.close * 100) for b in bars]
    held = np.array(cell._held(cell.Cell(rule, asked[0], days[0], days[-1]), bars))
    assert held.any() and not held.all()
    own = market.weights[:, 0] > 0
    assert (own == held).all(), "the holdings are not the winner's own rule's"
    again = judge_book.run(market.closes, market.weights, market.book.equity[0], judge_book.Costs())
    assert again.equity == market.book.equity
    assert crashes == judge_board_crash.named(tuple(days))
    pooled = replace(won, lines=3)
    with pytest.raises(judge_trawl.Refused, match="pooled over 3 lines"):
        judge_trawl.stored(door)(pooled)
