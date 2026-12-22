"""The morning pre-flight clears what an order test left resting, through the desk step's own
clear-up, before it reads the paper account, and names each order it cleared."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
import test_command as tc

from desk import clearance, command, halt, paper

MON = datetime(2026, 12, 21, 7, 15, tzinfo=UTC)


def test_the_preflight_cancels_what_an_order_test_left_resting_before_it_reads_the_account(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Fri 18 Dec 20:53 the US order test lost its link and left a 1 MU buy limit and a 1 MU sell
    stop resting under its own client; the desk's step clears exactly those before its check,
    and the pre-flight read them as not the desk's book. It asks the same clear-up first."""
    asked: list[str] = []
    cleared = ["conf6us2053-MU: buy limit for 1 cancelled", "conf6us2053-MU-stop: stop cancelled"]

    def leftovers(*_: object) -> list[str]:
        asked.append("leftovers")
        return cleared

    def check(*_: object) -> SimpleNamespace:
        asked.append("account")
        return SimpleNamespace(found=())

    monkeypatch.setattr(command, "order_test_leftovers", leftovers)
    monkeypatch.setattr(clearance, "check", check)
    line = command._account(tmp_path, MON, paper.Door(paper.DESK))
    assert asked == ["leftovers", "account"], f"the account was read before the clear-up: {asked}"
    assert line.startswith("it is the desk's book"), line
    assert all(order in line for order in cleared), f"the cleared orders unnamed: {line}"


def test_a_nightly_record_not_on_file_lifts_no_halt_and_is_named_not_ready(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A nightly record the pre-flight cannot find is NOT READY and named, never ready and never
    a NO-GO; its own halt is lifted only on records it read green, never on a missing one."""
    tc._world(monkeypatch)
    desk, names = tmp_path / "desk", [name for name, _ in command.JOB_RECORDS]
    assert tc._bare(tmp_path, tc.MON, "--preflight", **tc.KEYS) == 1, "no nightly record: READY"
    line = capsys.readouterr().out
    assert "NOT READY. " in line and "NO-GO" not in line, line
    wrong = line.partition(" Ready: ")[0]
    assert all(f"{name}: " in wrong for name in names), f"a missing record unnamed: {line}"
    assert not halt.in_force(desk), "a record not on file is no NO-GO"
    (desk / "deep.record").write_text("RED: BROKEN\n", encoding="utf-8")
    assert tc._bare(tmp_path, tc.MON, "--preflight", **tc.KEYS) == 1
    assert "NO-GO" in capsys.readouterr().out
    (own,) = (h for h in halt.in_force(desk) if h.by == command.PREFLIGHT)
    (desk / "deep.record").unlink()
    tue = tc.MON + timedelta(days=1)
    (tmp_path / "quality.record").write_text("ok at 2026-11-17T07:00Z\n", encoding="utf-8")
    assert tc._bare(tmp_path, tue, "--preflight", **tc.KEYS) == 1, "a missing deep run: READY"
    line = capsys.readouterr().out
    wrong, _, ready = line.partition(" Ready: ")
    assert "NOT READY, BUT NO BUY GOES" in wrong and f"{names[0]}: " in wrong, line
    assert f"{names[1]}: ok at 2026-11-17T07:00Z" in ready, line
    assert halt.in_force(desk) == (own,), "a red deep run halt lifted once its record went"
