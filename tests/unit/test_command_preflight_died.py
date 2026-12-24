"""Only an order or money fault halts buying (his 22 Dec "ok.", O656; O753): a nightly run that
ended with no verdict is told each morning with its age, and a red verdict still halts."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from pathlib import Path

import pytest
import test_command as tc

from desk import command, halt

GREEN = "SIMCITY GREEN, 2026-11-14 23:00 UTC"
APART = "RED: SIMCITY RED, 2026-11-15 22:45 UTC. Red because: book apart, no fault planted."
DIED = "RED: SIMCITY DIED, 2026-11-15 23:15 UTC: PermissionError: [WinError 5] Access is denied"
UNREAD = (
    "AAPL 2026-11-13: the broker gave no bar to check against: "
    "Refused(reason='AAPL: no 1d bars heard in 45 s of asking', holds_none=False)"
)
WRONG = "VUSA 2026-11-13: the close held is 101, the broker's is 99"
AT = " at 2026-11-15T23:15Z"


@pytest.fixture
def morning(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> Callable[..., str]:
    """A pre-flight on the rows given of one nightly record: its one line."""
    tc._world(monkeypatch)
    (tmp_path / "desk").mkdir()

    def asked(*rows: str, file: str = "desk/deep.record", days: int = 0) -> str:
        (tmp_path / file).write_text("".join(f"{row}\n" for row in rows), encoding="utf-8")
        tc._run(tmp_path, tc.MON + timedelta(days=days), "--preflight", **tc.KEYS)
        return capsys.readouterr().out

    return asked


def test_a_simcity_night_that_died_with_no_verdict_is_told_never_a_halt_and_a_red_one_still_halts(
    morning: Callable[..., str], tmp_path: Path
) -> None:
    """13 Dec's night died on a file error and gave a NO-GO; a night's own red still does."""
    for rows in ((DIED,), (GREEN, DIED)):
        line = morning(*rows)
        assert "NOT READY. the last deep run: Stale: 8 hours old, no verdict: " in line, line
        assert "PermissionError" in line and "NO-GO" not in line, line
        assert not halt.in_force(tmp_path / "desk")
    line = morning(GREEN, APART)
    assert f"NO-GO. the last deep run: ValueError: {APART}" in line, line
    assert halt.in_force(tmp_path / "desk")


def test_a_red_night_is_never_hidden_by_a_later_one_that_died(
    morning: Callable[..., str], tmp_path: Path
) -> None:
    """22 Dec: a red night at 22:45, a dead one at 23:30, one pre-flight after both."""
    line = morning(GREEN, APART, DIED, DIED)
    assert "NO-GO. " in line and APART in line and DIED in line, line
    assert halt.in_force(tmp_path / "desk")


@pytest.mark.parametrize(
    ("then", "lifts"),
    [
        ((GREEN,), True),
        ((GREEN, DIED), True),
        (("SIMCITY GREEN, 2026-11-10 23:00 UTC",), True),
        ((APART, DIED), False),
        ((DIED,), False),
        (("SIMCITY GREEN, no date",), False),
    ],
)
def test_a_dead_or_stale_night_keeps_no_halt_whose_cause_a_green_one_ended(
    morning: Callable[..., str], tmp_path: Path, then: tuple[str, ...], lifts: bool
) -> None:
    """The pre-flight's own halt lifts on the last verdict kept, and never where there is none."""
    morning(APART)
    assert halt.in_force(desk := tmp_path / "desk")
    line = morning(*then, days=1)
    assert bool(halt.in_force(desk)) is not lifts, line


@pytest.mark.parametrize(
    ("row", "halts"),
    [
        (f"RED: {UNREAD}{AT}", False),
        (f"RED: {UNREAD}; {UNREAD}{AT}", False),
        (f"RED: {WRONG}{AT}", True),
        (f"RED: {UNREAD}; {WRONG}; {UNREAD}{AT}", True),
        (f"RED: {UNREAD}; {WRONG}{AT}", True),
        (f"RED: {UNREAD.replace('False', 'True')}{AT}", True),
        (f"RED: {UNREAD.replace('False', 'True')}; {UNREAD}{AT}", True),
        ("RED: anything not recognised" + AT, True),
    ],
)
def test_a_price_the_broker_was_silent_on_is_told_and_one_it_contradicts_halts(
    morning: Callable[..., str], tmp_path: Path, row: str, halts: bool
) -> None:
    """24 Dec: the broker's silence gave a NO-GO, though no price was found wrong."""
    line = morning(row, file="quality.record")
    assert ("NO-GO" in line) is halts, line
    assert "the quality record: " in line.partition(" Ready: ")[0], line
    assert [h.by for h in halt.in_force(tmp_path / "desk")] == [command.PREFLIGHT] * halts
