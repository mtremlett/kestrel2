"""After a big fall a judged strategy's ticket waits for his restart rule (Part of RB-1014)."""

from datetime import date, timedelta
from pathlib import Path

import pytest
from test_balanced import quiet
from test_day_standing import _keep, _rec
from test_tickets import DAYS, Home, _bar, _ready, _refused

from desk import day_parts, strategy
from desk.lines import YARDSTICK

FELL, WON = date(2025, 10, 31), date(2025, 11, 3)


def _fallen(folder: Path, lost: int) -> Home:
    """A desk that lost so much on 31 October and won 20,000 pounds back on 3 November, a ticket
    in its hands on the 11th, the S&P 500's pound fund rising all year and no cause written."""
    folder.mkdir()
    made = Home(folder)
    before = [DAYS[0] - timedelta(n) for n in range(400, 0, -1)]
    sessions = [on for on in before if on.weekday() < 5]
    rising = [_bar(on, f"{60 + n / 10:.2f}") for n, on in enumerate(sessions)]
    made.prices[YARDSTICK] = rising + [_bar(on, "100") for on in DAYS]
    _keep(made.root, _rec(FELL, -lost), _rec(WON, 20_000))
    quiet(made.root, DAYS[1])
    return _ready(made)


def test_after_a_big_fall_a_tickets_buy_waits_for_the_restart_rule_and_his_release_lifts_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(strategy, "STRATEGIES", {})  #: the desk's own rules decide nothing here
    small = _fallen(tmp_path / "small", 30_000)  #: 35,100 is the limit: never reached
    assert [s.filled for s in small.round(DAYS[1])] == [1]
    released = _fallen(tmp_path / "released", 40_000)
    (released.root / day_parts.FALL_RELEASE).write_text(WON.isoformat(), encoding="utf-8")
    assert [s.filled for s in released.round(DAYS[1])] == [1]
    _refused(_fallen(tmp_path / "fallen", 40_000), DAYS[1], "restart refused")
