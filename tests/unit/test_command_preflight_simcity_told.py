"""The SimCity night is told, not a gate (NORTH_STAR T6; M9: only an order or money fault may
stop buying): a night red only because its planted-fault worlds' counts rose against an earlier
night is told each morning, rows and all, and never halts buying; a red naming a fault of the
desk's own, such as a book apart with no fault planted, still halts."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
import test_command as tc

from desk import halt

GREEN = "SIMCITY GREEN, 2026-11-14 23:00 UTC"
ROSE = (
    "RED: SIMCITY RED, 2026-11-15 22:45 UTC. The desk lived 20 seeded worlds. "
    "RED BY NAME: DOUBLED: book not the broker's, a stop is cancelled by hand "
    "(was 21, now 45, first world 80); NEW: book not the broker's, CRASH, PARTIAL "
    "(1, first world 13)."
)
APART = "RED: SIMCITY RED, 2026-11-15 22:45 UTC. Red because: book apart, no fault planted."


@pytest.fixture
def morning(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> Callable[..., str]:
    """A pre-flight on the rows given of the SimCity night's record: its one line."""
    tc._world(monkeypatch)
    (tmp_path / "desk").mkdir()

    def asked(*rows: str) -> str:
        record = tmp_path / "desk/deep.record"
        record.write_text("".join(f"{row}\n" for row in rows), encoding="utf-8")
        tc._run(tmp_path, tc.MON, "--preflight", **tc.KEYS)
        return capsys.readouterr().out

    return asked


def test_a_simcity_night_red_only_by_counts_risen_against_another_night_is_told_never_a_halt(
    morning: Callable[..., str], tmp_path: Path
) -> None:
    """23 Dec: a night red only by 'DOUBLED: a stop is cancelled by hand (21 to 45)' halted
    buying 07:15-12:24 and the paper day did not count; 25 Dec's night is red the same way."""
    line = morning(GREEN, ROSE)
    assert "NO-GO" not in line, line
    assert "DOUBLED: book not the broker's, a stop is cancelled by hand" in line, line
    assert "NEW: book not the broker's, CRASH, PARTIAL" in line, line
    assert not halt.in_force(tmp_path / "desk")
    line = morning(GREEN, ROSE.replace("; NEW", "; BROKEN: a book apart (1, first world 3); NEW"))
    assert "NO-GO" in line and halt.in_force(tmp_path / "desk"), line
    line = morning(GREEN, APART)
    assert f"NO-GO. the last deep run: ValueError: {APART}" in line, line
    assert halt.in_force(tmp_path / "desk")
