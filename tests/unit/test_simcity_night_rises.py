"""SimCity: a night is set beside the last of its own worlds, and a real rise is red."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from pathlib import Path

import pytest
from test_simcity import NOW
from test_simcity_night import APART, _made, _night

from desk import simcity_night


def test_a_night_is_compared_with_the_last_night_of_the_same_worlds_and_a_real_rise_is_still_red() -> (  # noqa: E501 - the check name is fixed
    None
):
    """RB-352: worlds 0-39 were set beside 40-79 and came out DOUBLED. Beside their own last
    night the same count is no rise; a real rise or a new break on them still is."""
    nights = [_night("2026-12-18", 16, "0-39"), _night("2026-12-19", 5, "40-79")]

    def red(count: int, seeds: str, **more: int) -> tuple[str, ...]:
        rows = {k: simcity_night.Finding(n, 19) for k, n in {APART: count, **more}.items()}
        return simcity_night.alarms(rows, 40, nights, seeds)

    assert red(16, "0-39") == red(31, "0-39") == ()
    assert red(32, "0-39") == (f"DOUBLED: {APART} (was 16, now 32, first world 19)",)
    assert red(16, "0-39", broke=1) == ("NEW: broke (1, first world 19)",)
    assert red(10, "40-79") == (f"DOUBLED: {APART} (was 5, now 10, first world 19)",)


def test_worlds_with_no_night_of_their_own_are_judged_as_strictly_as_before() -> None:
    """No red turns green for want of a night: worlds never lived before, or lived only by a
    night that died, stay beside the last night of as many."""
    rows = {APART: simcity_night.Finding(16, 19)}
    others = [_night("2026-12-18", 16, ""), _night("2026-12-19", 5, "40-79")]
    assert simcity_night.alarms(rows, 40, others, "0-39") == simcity_night.alarms(rows, 40, others)
    assert simcity_night.alarms(rows, 40, others, "0-39")[0].startswith("DOUBLED")
    dead = [*others, _night("2026-12-20", 0, "0-39", None)]
    (rise,) = simcity_night.alarms(rows, 40, dead, "0-39")
    assert rise.startswith("DOUBLED")


def test_the_same_rows_after_a_red_night_of_the_same_worlds_are_said_and_never_passed_in_silence(
    tmp_path: Path,
) -> None:
    """RB-352: 21 Dec's worlds are lived again that night beside their own red run, so nothing is
    new or doubled: green, and its words name each row still standing, each night until gone."""
    row, worlds = simcity_night.Finding, range(40)

    def lived(at: datetime, rows: dict[str, simcity_night.Finding]) -> simcity_night.Night:
        made = _made(rows)
        before = simcity_night.begun(tmp_path, at, worlds)
        return simcity_night.ended(tmp_path, at, before, made, str(worlds))

    morning = simcity_night.Past("2025-01-01T04:55", 40, "RED", {APART: 16, "left out: V": 40})
    simcity_night.keep(tmp_path, [replace(morning, seeds="0-39")])
    seen = {APART: row(16, 19), "left out: V": row(40, 0)}
    for _ in range(2):  #: beside the red night, then beside the green repeat of it
        again = lived(NOW, seen)
        assert again.green and again.again == (APART,)
        assert "STILL UNEXPLAINED since a red night" in again.words()
        assert f"{APART} (16)" in again.words() and "left out: V (40)" not in again.words()
    new = lived(NOW, {**seen, "fresh": row(1, 3)})
    assert not new.green and new.alarms == ("NEW: fresh (1, first world 3)",)
    repeat = lived(NOW, {**seen, "fresh": row(1, 3)})
    assert not repeat.green and repeat.alarms == new.alarms, "RB-666: a repeat clears nothing"
    assert repeat.again == (APART,)
    worse = lived(NOW, {**seen, APART: row(32, 19)})
    assert not worse.green and worse.again == (), "a row that rose is an alarm, not a repeat"
    gone = lived(NOW, {"left out: V": row(40, 0)})
    assert gone.green and gone.again == () and "UNEXPLAINED" not in gone.words()


@pytest.mark.parametrize("first", ["GREEN", "RED"])
def test_a_red_night_lived_again_is_red_until_its_rows_are_as_before_they_rose(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, first: str
) -> None:
    """RB-666, 23 Dec: a red night was the next one's measure, so its mere repeat came out green
    and would have lifted a halt. Its alarms stand until the row is back under what raised them,
    however many nights of theirs, of other worlds or dead ones pass."""
    simcity_night.keep(tmp_path, [_night("2026-12-20", 7, "range(80, 100)", first)])

    def lived(count: int, seeds: str) -> simcity_night.Night:
        made = _made({APART: simcity_night.Finding(count, 84, {84: count})})
        return simcity_night.ended(tmp_path, NOW, simcity_night.past(tmp_path), made, seeds)

    rose = (f"DOUBLED: {APART} (was 7, now 57, first world 84)",)
    assert lived(57, "range(80, 100)").alarms == rose
    if first == "GREEN":  #: other worlds, with no night of their own: beside the good night too
        for _ in range(2):
            assert lived(57, "range(0, 40)").alarms == rose
        assert lived(3, "range(0, 40)").green, "these worlds are well, and clear their own alone"
    died = replace(
        simcity_night.past(tmp_path)[-1], verdict=None, rows={}, by_world=None, risen=None
    )
    simcity_night.keep(
        tmp_path, [*simcity_night.past(tmp_path), replace(died, seeds="range(80, 100)")]
    )
    monkeypatch.setattr(simcity_night, "NIGHTS_KEPT", 3)  #: the night before the red one ages out
    for _ in range(5):  #: the same worlds on the same desk
        again = lived(57, "range(80, 100)")
        assert not again.green and again.alarms == rose
    assert [n.rows[APART] for n in simcity_night.past(tmp_path)] == [57] * 3, "the 7 is gone"
    grown = lived(60, "range(80, 100)").alarms
    assert grown == (f"DOUBLED: {APART} (was 7, now 60, first world 84)",)
    assert lived(14, "range(80, 100)").alarms, "twice what it was is what raises it"
    assert lived(13, "range(80, 100)").green, "under what raised it: cleared"
