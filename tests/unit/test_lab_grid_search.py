"""The search of a whole family of settings over one line, carried on where it was stopped
(RB-823): folded into the fast engine, `lab/grid.py`, as the one-engine guard asks."""

from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import pytest
from test_strategy import _walk

from lab import grid, history_bars

#: (fast, slow): a tiny list of the EMA cross, the family searched first.
SETTINGS = ((5, 21), (9, 21), (12, 50), (20, 100))
STOPS = 3  #: his three, each laid over every setting


def test_a_stopped_search_carried_on_equals_the_unbroken_one(tmp_path: Path) -> None:
    """`search(family, bars, settings, file)` keeps a row for each setting and stop in the
    file and gives back `rows`, every row the file holds, and `tried`, how many they are;
    `most` stops it after that many more settings, and the same call carries on."""
    bars = _walk(3, 800)
    assert bars[-1].day <= history_bars.SEALED_TO
    whole = grid.search("ema_cross", bars, SETTINGS, tmp_path / "whole")
    assert whole.tried == len(whole.rows) == len(SETTINGS) * STOPS

    file = tmp_path / "stopped"
    first = grid.search("ema_cross", bars, SETTINGS, file, most=2)
    assert first.tried == len(first.rows) == 2 * STOPS
    assert file.is_file()
    more = grid.search("ema_cross", bars, SETTINGS, file, most=1)
    assert more.tried == len(more.rows) == 3 * STOPS, "it started again, not carried on"
    assert list(more.rows)[: 2 * STOPS] == list(first.rows)
    done = grid.search("ema_cross", bars, SETTINGS, file)
    assert done.tried == whole.tried
    assert list(done.rows) == list(whole.rows)
    again = grid.search("ema_cross", bars, SETTINGS, file)
    assert (again.tried, list(again.rows)) == (whole.tried, list(whole.rows))
    with pytest.raises(ValueError, match="other bars"):
        grid.search("ema_cross", bars[:-1], SETTINGS, file)

    with pytest.raises(ValueError, match="no year"):
        grid.search("ema_cross", bars[:1], SETTINGS, tmp_path / "one")
    sealed = replace(bars[-1], day=history_bars.SEALED_TO + timedelta(1))
    with pytest.raises(ValueError, match="seal"):
        grid.search("ema_cross", (*bars, sealed), SETTINGS, tmp_path / "sealed")


def test_a_row_buys_at_the_next_open_on_what_was_known_and_pays_its_costs(tmp_path: Path) -> None:
    """A row's `trades` are (bar bought, bar sold or None, price bought, price sold or None), and
    its `gain` is what a pound became, less one, after costs."""
    bars = _walk(3, 800)
    rows = grid.search("ema_cross", bars, SETTINGS[:1], tmp_path / "whole").rows
    closed = [trade for row in rows for trade in row.trades if trade[1] is not None]
    assert len(closed) >= 3
    for row in rows:
        gross, legs = 1.0, 0
        for bought, sold, paid, got in row.trades:
            assert float(paid) == float(bars[bought].open)
            if got is not None:
                assert sold is not None and sold > bought
                gross, legs = gross * float(got) / float(paid), legs + 2
        assert row.gain < gross - 1, "no cost was paid"
        assert row.gain == pytest.approx(gross * (1 - float(grid.LEG)) ** legs - 1)
    entry = rows[0].trades[1][0]
    last = bars[entry]
    for close in (last.low, last.high):  # the bar bought on may end anyhow: it was not known
        until = (*bars[:entry], replace(last, close=close))
        cut = grid.search("ema_cross", until, SETTINGS[:1], tmp_path / f"cut{close}").rows
        assert [x[0] for x in cut[0].trades] == [x[0] for x in rows[0].trades[:2]]
        assert float(cut[0].trades[1][2]) == float(last.open)
