"""The store fill beside a line whose short history has a hole in its middle."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import Any

import pytest
from test_store_fill import B, Rig, W

from desk import backfill, store_fill
from desk.store import Refused


def test_a_session_missing_mid_history_is_asked_for_once_and_a_day_the_line_never_traded_is_not(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """20 Dec: GLD held no five-minute bars from May to October and read green (root-blocker
    row 296). ABT holds daily bars every session from 2 to 25 November and one-minute bars on
    each but the week of 16 November: that week is asked for from its first session. AOS holds
    no daily bar that week either, so it did not trade then and nothing is asked of it."""
    gives_none = lambda _line, _day: Refused("not reached")  # noqa: E731
    monkeypatch.setattr(backfill, "_broker", lambda _home, _now: gives_none)
    monkeypatch.setattr(backfill, "_archive", gives_none)
    monkeypatch.setattr(store_fill, "firsts", lambda _home, _also=(): {})  # depth out of reach
    rig = Rig(tmp_path)
    start = date(2026, 11, 2)
    days = [start + timedelta(k) for k in range(24) if (start + timedelta(k)).weekday() < 5]
    hole = {d for d in days if date(2026, 11, 16) <= d <= date(2026, 11, 20)}
    for day in days:
        rig.put(rig.long, "daily", W, day)
        if day not in hole:
            rig.put(rig.long, "daily", B, day)
            for ln in (W, B):
                rig.put(rig.hot, "1m", ln, datetime.combine(day, time(14, 30), UTC))
    sinces: dict[tuple[str, str], date | None] = {}
    plan = rig.plan

    def seen(wants: Any, now: datetime) -> Any:
        for want in wants:
            sinces[want.line.symbol, want.frame] = want.since
        return plan(wants, now)

    rig.plan = seen  # type: ignore[method-assign]
    rig.run()
    assert sinces.get(("ABT", "1m")) == date(2026, 11, 16), sinces
    assert ("AOS", "1m") not in sinces, sinces
