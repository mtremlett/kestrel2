"""Only an order or money fault halts buying (his 22 Dec "ok.", O656; O753; his 27 Dec "ok"): a
SimCity night, red or dead, is told each morning; a price check with no verdict is told with its
age, and one that found a price wrong halts."""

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
WORLD = "RED: SIMCITY DIED, 2026-11-15 23:15 UTC: Unprotected: VUSA holds 5 and no stop rests"
CHECKED = "green at 2026-11-12T23:45Z"  #: Thursday's check: one session ended unchecked since
WRONG = "VUSA 2026-11-13: the close held is 101, the broker's is 99"
AT = " at 2026-11-15T23:15Z"


@pytest.fixture
def morning(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> Callable[..., str]:
    """A pre-flight on the rows given of one nightly record: its one line."""
    tc._world(monkeypatch)
    tc._elsewhere(monkeypatch)
    (tmp_path / "desk").mkdir()

    def asked(*rows: str, file: str = "desk/deep.record", days: int = 0) -> str:
        (tmp_path / file).write_text("".join(f"{row}\n" for row in rows), encoding="utf-8")
        tc._run(tmp_path, tc.MON + timedelta(days=days), "--preflight", **tc.KEYS)
        return capsys.readouterr().out

    return asked


@pytest.mark.parametrize("night", [APART, WORLD, "RED: BROKEN", "RED: anything not recognised"])
def test_a_red_simcity_night_is_told_with_its_reason_and_never_halts_buying(
    morning: Callable[..., str], tmp_path: Path, night: str
) -> None:
    """25 Dec: a red night of invented trading halted the paper desk, whose book was right."""
    line = morning(GREEN, night)
    assert f"NOT READY. the last deep run: ValueError: {night}" in line, line
    assert "NO-GO" not in line and "NO BUY GOES" not in line, line
    assert not halt.in_force(tmp_path / "desk")


def test_a_halts_own_cause_is_said_before_a_red_simcity_night(
    morning: Callable[..., str], tmp_path: Path
) -> None:
    """A lost day's message keeps 160 characters of the halt's reason: with a red night and a
    wrong price on one morning, it names the price, which halts, before the night, told."""
    (tmp_path / "desk" / "deep.record").write_text(f"{APART}\n", encoding="utf-8")
    line = morning(f"RED: {WRONG}{AT}", file="quality.record")
    assert "NO-GO. the quality record: " in line and APART in line, line
    (own,) = halt.in_force(tmp_path / "desk")
    assert WRONG in own.why[:160], own.why


@pytest.mark.parametrize("night", [APART, DIED, "SIMCITY GREEN, 2026-11-10 23:00 UTC", GREEN])
def test_the_pre_flights_halt_is_lifted_whatever_the_simcity_night_says(
    morning: Callable[..., str], tmp_path: Path, night: str
) -> None:
    """25 Dec's halt, called on a red night, would have stood until a green one: it ends at the
    next pre-flight whose order and money checks pass."""
    own = halt.call(desk := tmp_path / "desk", tc.MON, "a red night", command.PREFLIGHT, his=False)
    assert halt.in_force(desk) == (own,)
    line = morning(night, days=1)
    assert not halt.in_force(desk) and "lifted the halt" in line, line


def test_a_simcity_night_that_died_with_no_verdict_is_told_with_its_age_and_the_last_greens(
    morning: Callable[..., str], tmp_path: Path
) -> None:
    """13 Dec's night died on a file error and gave a NO-GO."""
    for rows in ((DIED,), (GREEN, DIED)):
        line = morning(*rows)
        assert "NOT READY. the last deep run: Stale: 8 hours old with no verdict, " in line, line
        green = "last green 2026-11-14 23:00 UTC, 32 hours ago: "
        assert (green if len(rows) > 1 else "never a green on file: ") in line, line
        assert "PermissionError" in line and "NO-GO" not in line, line
        assert not halt.in_force(tmp_path / "desk")


def test_a_red_night_is_never_hidden_by_a_later_one_that_died(morning: Callable[..., str]) -> None:
    """22 Dec: a red night at 22:45, a dead one at 23:30, one pre-flight after both."""
    line = morning(GREEN, APART, DIED, DIED)
    assert "NOT READY. " in line and APART in line and DIED in line, line


@pytest.mark.parametrize(
    ("then", "lifts"),
    [
        (("green at 2026-11-16T23:45Z",), True),
        (("green at 2026-11-16T22:00Z", f"RED: {UNREAD} at 2026-11-16T23:15Z"), True),
        #: a green older than the halt ends no cause of it
        (("green at 2026-11-15T23:45Z", f"RED: {UNREAD} at 2026-11-16T23:15Z"), False),
        ((f"RED: {WRONG}{AT}", f"RED: {UNREAD} at 2026-11-16T23:15Z"), False),
        ((f"RED: {UNREAD} at 2026-11-16T23:15Z",), False),
        (("green, no date",), False),
        (("green at 2026-11-10T23:00Z",), False),
    ],
)
def test_a_price_check_with_no_verdict_keeps_no_halt_whose_cause_a_green_one_ended(
    morning: Callable[..., str], tmp_path: Path, then: tuple[str, ...], lifts: bool
) -> None:
    """The pre-flight's own halt lifts on the last verdict kept, and never where there is none."""
    morning(f"RED: {WRONG}{AT}", file="quality.record")
    assert halt.in_force(desk := tmp_path / "desk")
    line = morning(*then, file="quality.record", days=1)
    assert bool(halt.in_force(desk)) is not lifts, line


@pytest.mark.parametrize(
    ("kind", "judged"),
    [
        *((kind, False) for kind in ("PermissionError", "TimeoutError", "BrokenProcessPool")),
        *((kind, True) for kind in ("Unprotected", "Alarm", "RuntimeError", "OSError", "Error")),
    ],
)
def test_only_a_night_dead_of_a_named_machine_fault_is_told_as_one_with_no_verdict(
    morning: Callable[..., str], kind: str, judged: bool
) -> None:
    """Blind review of 24 Dec: a night that dies on an order fault is told as red, never as one
    that judged nothing."""
    line = morning(
        GREEN, f"RED: SIMCITY DIED, 2026-11-15 23:15 UTC: {kind}: PermissionError: words"
    )
    assert ("the last deep run: ValueError: " in line, "with no verdict" in line) == (
        judged,
        not judged,
    ), line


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
