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
CHECKED = "green at 2026-11-12T23:45Z"  #: Thursday's check: one session ended unchecked since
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
        assert "NOT READY. the last deep run: Stale: 8 hours old with no verdict, " in line, line
        green = "last green 2026-11-14 23:00 UTC, 32 hours ago: "
        assert (green if len(rows) > 1 else "never a green on file: ") in line, line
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
        (("SIMCITY GREEN, 2026-11-16 23:00 UTC",), True),
        (("SIMCITY GREEN, 2026-11-16 22:00 UTC", DIED.replace("11-15", "11-16")), True),
        ((GREEN, DIED), False),  #: a green older than the halt ends no cause of it
        (("SIMCITY GREEN, 2026-11-10 23:00 UTC",), False),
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
    ("kind", "halts"),
    [
        *((kind, False) for kind in ("PermissionError", "TimeoutError", "BrokenProcessPool")),
        *((kind, True) for kind in ("Unprotected", "Alarm", "RuntimeError", "OSError", "Error")),
    ],
)
def test_only_a_night_dead_of_a_named_machine_fault_is_told(
    morning: Callable[..., str], tmp_path: Path, kind: str, halts: bool
) -> None:
    """Blind review of 24 Dec: a night that dies on an order fault is one, and still halts."""
    died = f"RED: SIMCITY DIED, 2026-11-15 23:15 UTC: {kind}: PermissionError: words"
    line = morning(GREEN, died)
    assert ("NO-GO" in line, bool(halt.in_force(tmp_path / "desk"))) == (halts, halts), line


UNASKED = UNREAD.replace(
    "'AAPL: no 1d bars heard in 45 s of asking'",
    "'the broker was not asked for AAPL 2026-11-13: a desk round runs (08:00-08:30)'",
)


def _refused(reason: str) -> str:
    return UNREAD.replace("AAPL: no 1d bars heard in 45 s of asking", reason)


@pytest.mark.parametrize(
    ("row", "halts"),
    [
        (UNREAD, False),
        (f"{UNREAD}; {UNASKED}", False),
        (WRONG, True),
        (f"{UNREAD}; {WRONG}; {UNREAD}", True),
        (f"{UNREAD}; {WRONG}", True),
        (UNREAD.replace("False", "True"), True),
        (f"{UNREAD.replace('False', 'True')}; {UNREAD}", True),
        (_refused("AAPL: not a line of the desk, its unit is unknown"), True),
        (_refused("AAPL: listed in EUR, not in USD"), True),
        (_refused("the broker's 200: No security definition"), True),
        ("anything not recognised", True),
    ],
)
def test_a_price_the_broker_was_silent_on_is_told_and_any_other_refusal_halts(
    morning: Callable[..., str], tmp_path: Path, row: str, halts: bool
) -> None:
    """24 Dec: the broker's silence gave a NO-GO, though no price was found wrong."""
    line = morning(CHECKED, f"RED: {row}{AT}", file="quality.record")
    assert ("NO-GO" in line) is halts, line
    assert "the quality record: " in line.partition(" Ready: ")[0], line
    assert [h.by for h in halt.in_force(tmp_path / "desk")] == [command.PREFLIGHT] * halts


@pytest.mark.parametrize(
    ("green", "halts"),
    [
        ((CHECKED,), False),
        (("green at 2026-11-12T12:00Z",), True),  #: Thursday's session and Friday's unchecked
        (("green at 2026-11-11T23:45Z",), True),
        (("green, no date",), True),
        ((), True),
    ],
)
def test_prices_unchecked_for_over_one_trading_day_halt_and_the_last_checks_age_is_told(
    morning: Callable[..., str], tmp_path: Path, green: tuple[str, ...], halts: bool
) -> None:
    """The broker's silence is told for one session, with the last real check's age, no longer."""
    line = morning(*green, f"RED: {UNREAD}{AT}", file="quality.record")
    assert ("NO-GO" in line, bool(halt.in_force(tmp_path / "desk"))) == (halts, halts), line
    assert ("last green 2026-11-1" if "Z" in "".join(green) else "never a green on file") in line


def test_a_no_go_for_unchecked_code_keeps_its_halt_in_the_same_pre_flight(
    morning: Callable[..., str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The code is no part of CLEARS: its halt was called and lifted within the one pre-flight."""
    monkeypatch.setattr(command, "_git", tc._git_says(" M desk/book.py"))
    line = morning(GREEN)
    assert "NO-GO. the code: " in line and halt.in_force(tmp_path / "desk"), line


@pytest.mark.parametrize(
    ("at", "halts"),
    [("2026-11-13T23:45", False), ("2026-11-12T23:45", False), ("2026-11-12T12:00", True)]
    + [("2026-11-03T00:15", True)],
)
def test_a_green_price_check_older_than_one_ended_session_halts(
    morning: Callable[..., str], tmp_path: Path, at: str, halts: bool
) -> None:
    """Second blind review: a job that stopped running left a 319 h old green, no halt."""
    line = morning(f"green at {at}Z", file="quality.record")
    assert ("NO-GO" in line, bool(halt.in_force(tmp_path / "desk"))) == (halts, halts), line
    assert "prices unchecked for over one trading day: " in line or not halts, line
