"""The conformance command reads the broker's reasons, and a run stopped outside its steps."""

from __future__ import annotations

import csv
from collections.abc import Callable
from pathlib import Path

import pytest
from test_conformance import (
    ID,
    MON,
    NO,
    SEEN,
    WHY,
    _at,
    _pretend,
    _reference_lines_outside_lines,  # noqa: F401 - the module's autouse fixture, in force here too
    _run,
    _world,
)

from desk import conformance, paper


def test_a_reasons_read_that_times_out_marks_the_reason_unread_and_the_run_goes_on(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _world(monkeypatch)

    def slow(_door: paper.Door) -> dict[str, str]:
        raise TimeoutError("timed out")

    monkeypatch.setattr(conformance, "reasons", slow)
    assert _run(tmp_path, MON, "london") == 0
    with (tmp_path / "conformance" / "trades-london-20261116-1005.csv").open(newline="") as kept:
        rows = list(csv.reader(kept))[1:]
    assert [row[1] for row in rows[:-1]] == list(_pretend(0))
    assert {row[4] for row in rows[:-1]} == {"reason not read: timed out"}


def test_the_why_read_gives_each_cancelled_order_its_reason_but_not_in_a_desk_rounds_hours(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _world(monkeypatch)
    env = {"KESTREL2_DATA": str(tmp_path)}
    for now in (MON.replace(hour=8, minute=15), MON.replace(hour=14, minute=45), MON):
        asked = conformance.main(["--conformance-why"], env, _at(now))
        assert asked == (now.hour != 10)
    assert set(SEEN) == {223}  # read as the conformance desk, never the desk's 222
    first, second, said = capsys.readouterr().out.strip().split(chr(10), 2)
    assert "not read now" in first + second  # 08:15 and 14:45 are a desk round's
    assert said == f"{NO}: {WHY[NO]}{chr(10)}{ID.format(1)}: {conformance.GIVEN}"


def test_whatever_stops_a_run_outside_its_steps_the_account_is_still_put_back(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    broker, live = _world(monkeypatch), conformance.live

    def dies(
        side: conformance.Side, run: conformance.Plan, note: Callable[[str, str], None]
    ) -> list[str]:
        if side.broker is not broker:
            return live(side, run, note)  # the pretend broker's run, made first
        conformance._send(side, run.second)
        raise OSError("the record's disk")

    monkeypatch.setattr(conformance, "live", dies)
    with pytest.raises(OSError, match="the record's disk"):
        _run(tmp_path, MON, "london")
    assert (broker.submitted()[-1], broker.holdings()) == (ID.format(9), ())
