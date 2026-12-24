"""A SimCity night that died with no verdict is told in the morning, never a halt on buying."""

from __future__ import annotations

from pathlib import Path

import pytest
import test_command as tc

from desk import command, halt

DIED = (
    "RED: SIMCITY DIED, 2026-11-15 22:50 UTC: TimeoutError: SimCity stuck in the worlds: "
    "no end in 7200 s"
)
FOUND = (
    "RED: SIMCITY RED, 2026-11-15 23:40 UTC. The desk lived 20 seeded worlds. On 98 days the "
    "book was not the broker's and the profit withheld."
)


def test_a_simcity_night_that_died_with_no_verdict_is_told_never_a_halt_and_a_red_one_still_halts(  # noqa: E501 the card names this check
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """22 Dec 11:18 he said ok to a dead SimCity night only telling him (O656): 20 Dec 22:50
    and 22 Dec 23:30 the night died on a time-out and a broken pool, each a NO-GO that halts
    every buy though it found nothing. A night that died is named in the line and halts nothing;
    a night red for its own findings (a book apart from the broker's) still halts buying."""
    tc._world(monkeypatch)
    desk, deep = tmp_path / "desk", tmp_path / "desk" / "deep.record"
    desk.mkdir(exist_ok=True)
    (tmp_path / "quality.record").write_text("ok at 2026-11-15T23:00Z\n", encoding="utf-8")
    deep.write_text(f"{DIED}\n", encoding="utf-8")
    tc._bare(tmp_path, tc.MON, "--preflight", **tc.KEYS)
    line = capsys.readouterr().out
    assert "NO-GO" not in line, f"a night that died halted buying: {line}"
    assert not [h for h in halt.in_force(desk) if h.by == command.PREFLIGHT], line
    wrong = line.partition(" Ready: ")[0]
    assert "the last deep run: " in wrong and "SIMCITY DIED" in wrong, f"not told: {line}"
    deep.write_text(f"{DIED}\n{FOUND}\n", encoding="utf-8")
    tc._bare(tmp_path, tc.MON, "--preflight", **tc.KEYS)
    assert "NO-GO" in capsys.readouterr().out, "a red night with its own findings must halt"
    assert [h for h in halt.in_force(desk) if h.by == command.PREFLIGHT]
