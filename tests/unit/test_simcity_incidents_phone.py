"""simcity_incidents: desk-day's Undelivered of 22 December (WinError 10054), lived as a
scenario: green when a phone the network cuts off is a wait, red when it is an error again."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

import pytest
from test_simcity import NOW, RATES, SHORT, WIDE

from desk import running_say, simcity, simcity_incidents


def test_a_phone_the_network_cuts_off_is_a_wait_and_the_census_counts_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """22 December: desk-day, Undelivered (WinError 10054); the census counts it."""
    event = ((simcity_incidents.NO_ANSWER, simcity_incidents.phone_cut_off),)
    monkeypatch.setattr(simcity, "MORNINGS", event)
    monkeypatch.setattr(simcity, "eventful", lambda rng, *_: rng.randrange(10**9) < 0)
    result = simcity.run(tmp_path / "read", SHORT, WIDE, RATES, NOW, (1,))
    assert simcity_incidents.NO_ANSWER not in str(result.broken)
    assert simcity_incidents.NO_ANSWER in result.census["day.run"]

    def raised(_root: Path, _now: datetime, faults: Sequence[Exception]) -> None:
        raise faults[0]  #: the wait's handling removed: a shut door is an error again

    monkeypatch.setattr(running_say, "_raise_or_note", raised)
    result = simcity.run(tmp_path / "refused", SHORT, WIDE, RATES, NOW, (1,))
    assert any(simcity_incidents.NO_ANSWER in broken for broken in result.broken)
