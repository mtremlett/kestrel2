"""The family search: every setting of a family with each of his stops, kept as it goes."""

from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_strategy import _walk

from desk.strategy_parts import _Exponential
from lab import grid_search, history_bars

#: (fast, slow): a tiny list of the EMA cross, the family searched first.
SETTINGS = ((5, 21), (9, 21), (12, 50), (20, 100))
STOPS = 3  #: his three, each laid over every setting


def test_a_stopped_search_carried_on_equals_the_unbroken_one(tmp_path: Path) -> None:
    """`search(family, bars, settings, file)` keeps a row for each setting and stop in the
    file and gives back `rows`, every row the file holds, and `tried`, how many they are;
    `most` stops it after that many more settings, and the same call carries on."""
    bars = _walk(3, 800)
    assert bars[-1].day <= history_bars.SEALED_TO
    whole = grid_search.search("ema_cross", bars, SETTINGS, tmp_path / "whole")
    assert whole.tried == len(whole.rows) == len(SETTINGS) * STOPS

    file = tmp_path / "stopped"
    first = grid_search.search("ema_cross", bars, SETTINGS, file, most=2)
    assert first.tried == len(first.rows) == 2 * STOPS
    assert file.is_file()
    more = grid_search.search("ema_cross", bars, SETTINGS, file, most=1)
    assert more.tried == len(more.rows) == 3 * STOPS, "it started again, not carried on"
    assert list(more.rows)[: 2 * STOPS] == list(first.rows)
    done = grid_search.search("ema_cross", bars, SETTINGS, file)
    assert done.tried == whole.tried
    assert list(done.rows) == list(whole.rows)
    again = grid_search.search("ema_cross", bars, SETTINGS, file)
    assert (again.tried, list(again.rows)) == (whole.tried, list(whole.rows))

    sealed = replace(bars[-1], day=history_bars.SEALED_TO + timedelta(1))
    with pytest.raises(ValueError, match="seal"):
        grid_search.search("ema_cross", (*bars, sealed), SETTINGS, tmp_path / "sealed")


def test_a_row_buys_at_the_next_open_on_what_was_known_and_pays_its_costs(tmp_path: Path) -> None:
    """A row's `trades` are (bar bought, bar sold or None, price bought, price sold or None), and
    its `gain` is what a pound became, less one, after costs."""
    bars = _walk(3, 800)
    rows = grid_search.search("ema_cross", bars, SETTINGS[:1], tmp_path / "whole").rows
    closed = [trade for row in rows for trade in row.trades if trade[1] is not None]
    assert len(closed) >= 3
    for row in rows:
        gross = 1.0
        for bought, sold, paid, got in row.trades:
            assert float(paid) == float(bars[bought].open)
            assert (sold is None) == (got is None)
            if sold is not None and got is not None:
                assert sold > bought
                gross *= float(got) / float(paid)
        assert row.gain < gross - 1, "no cost was paid"
    entry = rows[0].trades[1][0]
    last = bars[entry]
    for close in (last.low, last.high):  # the bar bought on may end anyhow: it was not known
        until = (*bars[:entry], replace(last, close=close))
        cut = grid_search.search("ema_cross", until, SETTINGS[:1], tmp_path / f"cut{close}").rows
        assert [x[0] for x in cut[0].trades] == [x[0] for x in rows[0].trades[:2]]
        assert float(cut[0].trades[1][2]) == float(last.open)


def test_every_fixed_stop_row_is_a_plain_loops_and_a_planted_best_is_found(tmp_path: Path) -> None:
    """Each row under the fixed stop trades as a plain loop of the desk's own averages does, and on
    a line that turns every 30 bars the quick pair is found best, the slow one worst."""
    bars = _walk(5, 900)
    for row in grid_search.search("ema_cross", bars, SETTINGS, tmp_path / "walk").rows:
        if row.stop != "fixed":
            continue
        fast, slow = (_Exponential(n) for n in row.setting)
        holding, was, level, decided = False, None, Decimal(0), []
        for bar in bars:
            f, s = fast.add(bar.close), slow.add(bar.close)
            if f is None or s is None:
                decided.append(False)
                continue
            wants = f >= s if holding else f > s and was is False
            was = f > s
            if holding:
                holding = wants and bar.close > Decimal("0.97") * level
            elif holding := wants:
                level = bar.close
            decided.append(holding)
        moves = [n + 1 for n in range(1, len(bars) - 1) if decided[n] != decided[n - 1]]
        assert [t[0] for t in row.trades] == moves[0::2][: len(row.trades)]
        assert [t[1] for t in row.trades if t[1] is not None] == moves[1::2]
    turning = [Decimal(400 + 4 * min(n % 60, 60 - n % 60)) for n in range(600)]
    line = tuple(
        replace(b, open=c, high=c + 1, low=c - 1, close=c)
        for b, c in zip(bars, turning, strict=False)
    )
    rows = grid_search.search("ema_cross", line, ((5, 8), (60, 120)), tmp_path / "turning").rows
    assert min(rows, key=lambda r: r.gain).setting == (60, 120)
    assert max(rows, key=lambda r: r.gain).setting == (5, 8) and rows[0].gain > 0
