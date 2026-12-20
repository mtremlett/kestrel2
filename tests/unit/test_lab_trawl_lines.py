"""The trawl's lines and stops: which lines a pass takes, and a faulted stop."""

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from test_lab_sweep import _keep

from desk import bars
from desk.store import Bar
from lab import (
    ladder,
    trawl,
    trawl_board,
)
from lab.spec import SpecRule
from lab.universe import UNIVERSE, WATCHLIST

WINDOW = (date(2020, 1, 1), date(2020, 12, 31))
ROWS = ("faber_tactical", "weinstein_stage")


def test_a_stop_that_faulted_is_never_hidden_by_another_stop_that_won() -> None:
    won = trawl_board.Winner(
        "A.US", "row", "row[x=1]|fixed_stop", ("1",), 2, 9, 0.99, 1.0, None, None
    )
    fault = trawl_board.Refused("A.US", "row", f"{trawl.FAULT}OperationalError: database is locked")
    thin = trawl_board.Refused("A.US", "row", "no plateau")
    assert trawl.chosen([thin, won, fault]) is fault  # a stop unread is no stop beaten
    assert trawl.chosen([thin, won]) is won
    assert trawl.chosen([thin, fault]) is fault


def test_a_line_listed_after_the_windows_end_is_left_out_of_the_pass(tmp_path: Path) -> None:
    held, late = UNIVERSE[0], next(ln for ln in WATCHLIST if ln not in SpecRule.declared.universe)
    path = tmp_path / bars.LIVE
    _keep(tmp_path / "elsewhere", held, path=path)
    price = Decimal(5)
    after = [
        Bar(trawl.PASS_WINDOW[1] + timedelta(n), price, price, price, price, 1)
        for n in range(1, 21)
    ]
    with bars.writing(path, bars.Source.ARCHIVE) as opened:  # listed after the window ended
        opened.daily(late, after)
    chosen = trawl.lines(tmp_path)
    assert held in chosen and late not in chosen, "its every cell would be 'no bars in the window'"
    assert trawl.PASS_WINDOW[1] == ladder.END  # the one end the cell, the plan and this list share
