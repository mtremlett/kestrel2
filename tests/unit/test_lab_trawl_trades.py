"""A trawl winner's own trades, re-made from its line's stored prices for the new ladder."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk.lines import LINES, Line
from desk.store import Bar
from lab import cell, trawl_trades
from lab.cell import Cell, Trade
from lab.trawl_board import Winner

AAPL = next(line for line in LINES if line.symbol == "AAPL")
START = date(2020, 1, 1)
#: breakout_20_10 buys on bar 21 and sells on bar 23 (worked out in test_strategy)
SHAPE = [10] * 20 + [10.4, 11, 11, 9.4, 9.4]


def _bars(closes: Sequence[float]) -> tuple[Bar, ...]:
    half, prices = Decimal("0.5"), [Decimal(str(value)) for value in closes]
    return tuple(
        Bar(START + timedelta(n), p, p + half, p - half, p, 1) for n, p in enumerate(prices)
    )


def _winner(line: str) -> Winner:
    return Winner(line, "breakout", "breakout_20_10", ("20", "10"), 2, 40, 0.97, 1.1, "2.1", "1.4")


def test_a_trawl_winners_own_trades_are_made_from_its_lines_stored_prices_as_its_cell_made_them() -> (  # noqa: E501 the named check
    None
):
    bars = _bars(SHAPE)
    read: dict[Line, Sequence[Bar]] = {AAPL: bars}
    won = _winner(f"{AAPL.symbol}.{AAPL.venue}")

    made = trawl_trades.trades(won, (AAPL,), read.__getitem__)

    whole = Cell("breakout_20_10", AAPL, bars[0].day, bars[-1].day)
    assert made == cell.run(whole, bars).trades
    assert made, "the planted rise must give the winner a trade"
    with pytest.raises(ValueError, match="NOPE.LSE"):
        trawl_trades.trades(_winner("NOPE.LSE"), (AAPL,), read.__getitem__)


WON = "donchian_channel_breakout[entry.n=10,exit.n=10]"
OTHER = "donchian_channel_breakout[entry.n=20,exit.n=10]"


def _row(rule: str, code: str, trades: list[list[str | None]]) -> dict[str, object]:
    cell_ = [rule, "RR.", "LSE", "2000-01-01", "2026-11-13"]
    return {"cell": cell_, "code": code, "data": "d", "bars": 3660, "trades": trades}


def test_a_winners_trades_are_read_from_its_own_kept_cell_at_the_boards_code_and_none_is_refused(
    tmp_path: Path,
) -> None:
    failed = {"cell": [WON, "RR.", "LSE", "2000-01-01", "2026-11-13"], "code": "bad", "error": "x"}
    rows = [
        _row(WON, "old", [["2010-01-04", "2010-02-01"]]),
        _row(OTHER, "new", [["2011-03-01", "2011-04-01"]]),
        _row(WON, "new", [["2012-06-14", "2012-07-02"], ["2020-01-06", None]]),
        failed,
    ]
    (tmp_path / "LSE").mkdir()
    (tmp_path / "LSE" / "RR..jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    won = Winner("RR..LSE", "donchian", WON, ("10", "10"), 2, 40, 0.97, 1.1, "2.1", "1.4")
    assert trawl_trades.trades_of(won, tmp_path, "new") == (
        Trade(date(2012, 6, 14), date(2012, 7, 2)),
        Trade(date(2020, 1, 6), None),
    )
    for code in ("gone", "bad"):
        with pytest.raises(ValueError, match=rf"RR\.\.LSE.*entry\.n=10.*'{code}'"):
            trawl_trades.trades_of(won, tmp_path, code)
    with pytest.raises(ValueError, match=r"VUSA\.LSE"):
        trawl_trades.trades_of(replace(won, line="VUSA.LSE"), tmp_path, "new")
