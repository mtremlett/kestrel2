"""simcity_incidents: each incident scenario (a halt, a line outside an ISA, a parked yardstick
and the rest) is lived by the world and kept; a gapped yardstick left unrefused is red."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from test_simcity import NOW, RATES, SHORT, WIDE

from desk import (
    day_money,
    simcity,
)
from desk.incidents.dropped import DROPPED, dropped
from desk.incidents.gateway_silent import STOP_SILENT, gateway_silent
from desk.incidents.halted import HALTED, halted
from desk.incidents.locked import LOCKED, locked
from desk.incidents.minutes import LIVE, minutes
from desk.incidents.outside import OUTSIDE, outside
from desk.incidents.parked import PARKED, parked
from desk.incidents.silent import SILENT, silent
from desk.incidents.slow import SLOW, slow
from desk.incidents.stale import STALE, stale
from desk.incidents.unbarred import UNBARRED, unbarred
from desk.incidents.unheld import UNHELD, unheld


@pytest.mark.parametrize(
    ("words", "scenario"),
    [
        (HALTED, halted),
        (DROPPED, dropped),
        (OUTSIDE, outside),
        (PARKED, parked),
        (STALE, stale),
        (UNHELD, unheld),
        (UNBARRED, unbarred),
        (LOCKED, locked),
        (LIVE, minutes),
        (SILENT, silent),
        (SLOW, slow),
        (STOP_SILENT, gateway_silent),
    ],
)
def test_a_halt_a_line_outside_an_isa_and_a_parked_yardstick_are_lived_and_kept(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, words: str, scenario: Any
) -> None:
    monkeypatch.setattr(simcity, "EVENTS", ((words, scenario),))
    monkeypatch.setattr(simcity, "EVENTFUL", 1)
    result = simcity.run(tmp_path, SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert not any(words in broken for broken in result.broken)
    assert words in result.census["day.run"]


def test_without_refusing_a_gapped_yardstick_the_scenario_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(day_money, "close", lambda a, line, _upto: a[line][-1].close)
    monkeypatch.setattr(simcity, "EVENTS", ((PARKED, parked),))
    monkeypatch.setattr(simcity, "EVENTFUL", 1)
    result = simcity.run(tmp_path, SHORT, WIDE, RATES, NOW, (1, 2, 3))
    assert any(PARKED in broken for broken in result.broken)
