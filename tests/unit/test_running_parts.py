"""What running is built of: a restart gives back only a stop that belongs to a buy."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from functools import partial
from pathlib import Path

import pytest
import test_placing as tp
from test_paper import _account, _gateway
from test_reports import END, LISTED
from test_running import ACCOUNT, FILLS, MON

from desk import book, kill, paper, running
from desk.book_parts import keep
from desk.broker import Fill


def test_a_line_with_no_buy_of_the_desks_is_given_no_kept_stop_back_after_a_restart(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    kill.drill(tmp_path, MON)
    zoo = Fill("e1", "20261113-zoo_rsi2-IITU", "IITU", 26, Decimal(36), date(2026, 11, 13))
    book._record(tmp_path, [zoo])
    keep(tmp_path / book.STOPS, [book.LEVELS, ("None-stop", Decimal("324"))])
    bare = _account([tp.HELD])
    sent = _gateway(monkeypatch, bare, bare, [END], bare)
    broker = tp._paper(tmp_path)
    did = running.recover(
        tmp_path,
        broker,
        LISTED,
        MON.date(),
        paper.Door(paper.DESK),
        partial(book.collect, tmp_path, broker),
    )
    assert (did, sent[1:]) == ((), [ACCOUNT, FILLS, ACCOUNT])
