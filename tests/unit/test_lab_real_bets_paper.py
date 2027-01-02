"""RB-790: the different bets in the paper book are counted each night from what it holds."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from test_lab_judge_handoff import DAY, home  # noqa: F401 - the fixture, by this name
from test_lab_judge_trial import AFTER, _door

from desk import book
from desk.broker import Fill
from desk.command import ROOT
from desk.lines import TAG, Line
from desk.store import Bar
from desk.tickets import FRONT
from lab import judge_handoff, real_bets

#: what each line gains on the days of a turn of four: the two never move together
TURNS = {"VUSA": (2, -2, 2, -2), "SGLN": (2, 2, -2, -2)}


def _moving(line: Line) -> Sequence[Bar]:
    bars, turn = _door(line), TURNS.get(line.symbol.removesuffix(TAG))
    if turn is None:
        return bars
    out, close = [], Decimal(100)
    for n, bar in enumerate(bars):
        close += turn[n % 4]
        out.append(replace(bar, open=close, high=close, low=close, close=close))
    return out


def _fill(n: int, strategy: str, symbol: str, shares: int) -> Fill:
    order = f"{DAY:%Y%m%d}-{strategy}-{symbol}"
    return Fill(f"{symbol}{n}.01", order, symbol, shares, Decimal(100), DAY)


def test_two_strategies_holding_one_fund_are_one_bet_in_the_count_kept_each_night(
    home: Path,  # noqa: F811 - the fixture above
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = home / ROOT
    fills = [
        _fill(1, "rsi2_pullback", "VUSA", 3),
        _fill(2, "trend_50_200", "VUSA", 5),
        _fill(3, "supertrend_10_3", "SGLN", 2),
        _fill(4, "breakout_20_10", "SGLN", 1),
        _fill(5, "breakout_20_10", "SGLN", -1),
        _fill(6, f"{FRONT}rsi2_pullback", "VUSA", 1),  #: its ticket's buy, no fourth
    ]
    book._record(root, fills)
    assert judge_handoff.main(home, _moving, AFTER) == 0
    file = root / "paper_bets.json"
    assert file.is_file(), "no count of the paper book's different bets was kept"
    kept = json.loads(file.read_text(encoding="utf-8"))
    assert kept["day"] == DAY.isoformat() and kept["strategies"] == 3, "the sold one is not held"
    assert 1.7 < kept["today"] < 2 and 1 < kept["crash"] < kept["today"]
    assert "different bets" in capsys.readouterr().out
    book._record(root, [*fills, _fill(7, "supertrend_10_3", "SGLN", -2)])
    assert judge_handoff.main(home, _moving, AFTER) == 0
    kept = json.loads(file.read_text(encoding="utf-8"))
    assert kept["strategies"] == 2 and kept["today"] == pytest.approx(1)

    def unread(line: Line) -> Sequence[Bar]:
        return [] if line.symbol == "VUSA" else _moving(line)

    book._record(root, [_fill(8, "breakout_20_10", "SGLN", 4)])
    before = file.read_text(encoding="utf-8")
    assert "rsi2_pullback: no count" in " ".join(real_bets.night(root, unread, DAY))
    assert "never moves" in " ".join(real_bets.night(root, _door, DAY))  #: gold stands still
    assert file.read_text(encoding="utf-8") == before
    book._record(root, [_fill(9, "go_flat", "VUSA", -9), _fill(10, "go_flat", "SGLN", -4)])
    real_bets.night(root, _moving, DAY)
    kept = json.loads(file.read_text(encoding="utf-8"))
    assert (kept["strategies"], kept["today"], kept["crash"]) == (0, 0, 0)
