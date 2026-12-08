"""simcity_incidents: the pre-flight of 7 December, NOT READY on VHYG (a buy of the desk's own
waiting for the open, its stop already sized for it), lived as a morning of SimCity's own."""

from __future__ import annotations

from pathlib import Path

import pytest
from test_simcity import NOW, RATES, ROOM, SHORT

from desk import clearance, simcity, simcity_incidents


def test_a_buy_waiting_with_its_stop_sized_is_no_difference_and_without_that_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """7 Dec 07:15: 24 held, a stop for 25, a market buy of 1 waiting: named nowhere, it goes."""
    event = ((simcity_incidents.WAITING_BUY, simcity_incidents.waiting_buy),)
    monkeypatch.setattr(simcity, "MORNINGS", event)
    monkeypatch.setattr(simcity, "EVENTFUL", 10**9)
    result = simcity.run(tmp_path / "read", SHORT, ROOM, RATES, NOW, (1, 2, 3))
    assert simcity_incidents.WAITING_BUY not in str(result.broken)
    assert simcity_incidents.WAITING_BUY in result.census["day.run"]
    monkeypatch.setattr(clearance, "_waiting", lambda *_: {})  #: the waiting order uncounted
    result = simcity.run(tmp_path / "without", SHORT, ROOM, RATES, NOW, (1, 2, 3))
    assert any(simcity_incidents.WAITING_BUY in broken for broken in result.broken)
