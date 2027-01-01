"""RB-1181: a share outside the watched list is priced by the broker's own answer, and stored
as the broker's. The gateway played is test_history_broker_first's."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_history_broker_first import DAY, NOW, SHARE, _asks, _play

from desk import backfill, bars, fallbacks, history
from desk.lines import POLLED_LINES
from desk.store import Refused


def test_an_unwatched_us_share_the_broker_answers_is_priced_never_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert SHARE.symbol not in {line.symbol for line in POLLED_LINES}
    _play(monkeypatch)
    got = history.daily(NOW, tmp_path)([SHARE], DAY + timedelta(1))[SHARE]
    assert not isinstance(got, Refused), got
    assert [(b.day, b.close) for b in got] == [(DAY, Decimal("70.5"))]
    path = tmp_path / "long.db"
    wrote, named = backfill.fill(path, [(SHARE, DAY)], _asks(tmp_path), NOW.date())
    assert (wrote, named) == ([f"KO {DAY}: {bars.Source.IBKR.value}"], [])
    assert bars.by_day(path, SHARE) == {DAY: bars.Source.IBKR}
    assert not fallbacks.read(path)
