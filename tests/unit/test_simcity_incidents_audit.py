"""simcity_incidents: the store audit of 28 November, no end in its three hours (exit ?), lived
as a scenario: green when an unchanged store is judged again in no line, red when every line is."""

from __future__ import annotations

from pathlib import Path

import pytest
from test_simcity import NOW, RATES, ROOM, SHORT

from desk import audit, simcity, simcity_incidents


def test_an_unchanged_store_is_audited_again_judging_no_line_and_judging_each_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The audit keeps each line's answer by its rows and rules (#3922); without it, red."""
    event = ((simcity_incidents.AUDIT_AGAIN, simcity_incidents.audit_again),)
    monkeypatch.setattr(simcity, "MORNINGS", event)
    monkeypatch.setattr(simcity, "EVENTFUL", 10**9)
    result = simcity.run(tmp_path / "kept", SHORT, ROOM, RATES, NOW, (1,))
    assert simcity_incidents.AUDIT_AGAIN not in str(result.broken)
    assert simcity_incidents.AUDIT_AGAIN in result.census["day.run"]
    monkeypatch.setattr(audit, "_recalled", lambda *_: {})  #: 28 November: no audit remembered
    result = simcity.run(tmp_path / "again", SHORT, ROOM, RATES, NOW, (1,))
    assert any(simcity_incidents.AUDIT_AGAIN in broken for broken in result.broken)
