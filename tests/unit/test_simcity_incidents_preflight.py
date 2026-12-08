"""simcity_incidents: the preflight of 7 December (VHYG, its stop for 25 against a book of 24,
a market buy of 1 waiting for the open) lived as a scenario: green when the account is the
desk's book, red without the rule that weighs a waiting buy against its stop."""

from __future__ import annotations

from pathlib import Path

import pytest
from test_simcity import NOW, RATES, ROOM, SHORT

from desk import clearance, simcity, simcity_incidents


def test_a_buy_waiting_under_a_stop_sized_for_it_passes_the_preflight_and_without_that_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """7 Dec, preflight NOT READY: VHYG's stop for 25, the book 24, a buy of 1 waiting (#3472)."""
    event = ((simcity_incidents.SIZED_STOP, simcity_incidents.sized_stop),)
    monkeypatch.setattr(simcity, "MORNINGS", event)
    monkeypatch.setattr(simcity, "EVENTFUL", 10**9)
    result = simcity.run(tmp_path / "read", SHORT, ROOM, RATES, NOW, (1, 2, 3))
    assert simcity_incidents.SIZED_STOP not in str(result.broken)
    assert simcity_incidents.SIZED_STOP in result.census["day.run"]
    monkeypatch.setattr(clearance, "_waiting", lambda *_: {})  #: the waiting buy weighed by no rule
    result = simcity.run(tmp_path / "without", SHORT, ROOM, RATES, NOW, (1, 2, 3))
    assert any(simcity_incidents.SIZED_STOP in broken for broken in result.broken)
