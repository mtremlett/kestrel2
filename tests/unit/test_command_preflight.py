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


def test_a_nightly_record_not_on_file_is_not_ready_and_lifts_no_halt(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A nightly record the pre-flight cannot find is NOT READY by name, never ready and never a
    NO-GO; a red deep run's halt stays in force once its record goes missing."""
    tc._world(monkeypatch)
    monkeypatch.setattr(tc, "NIGHTLY", False)
    desk, tue = tmp_path / "desk", tc.MON + timedelta(days=1)
    assert tc._run(tmp_path, tc.MON, "--preflight", **tc.KEYS) == 1, "no nightly record: READY"
    wrong = capsys.readouterr().out.partition(" Ready: ")[0]
    assert "NOT READY" in wrong and "NO-GO" not in wrong, wrong
    assert all(name in wrong for name, _ in command.JOB_RECORDS), f"a missing one unnamed: {wrong}"
    assert not halt.in_force(desk), "a record never found called a halt"
    deep = desk / "deep.record"
    deep.write_text("RED: SIMCITY RED, 2026-11-15 23:20 UTC. A promise broke.\n", encoding="utf-8")
    assert tc._run(tmp_path, tc.MON, "--preflight", **tc.KEYS) == 1
    assert "NO-GO" in capsys.readouterr().out
    assert [h.by for h in halt.in_force(desk)] == [command.PREFLIGHT]
    deep.unlink()
    (tmp_path / "quality.record").write_text("green at 2026-11-17T06:45Z\n", encoding="utf-8")
    assert tc._run(tmp_path, tue, "--preflight", **tc.KEYS) == 1, "the red record gone: READY"
    wrong = capsys.readouterr().out.partition(" Ready: ")[0]
    assert "NOT READY" in wrong and "the last deep run" in wrong, wrong
    assert "the quality record" not in wrong, f"a green record found was named missing: {wrong}"
    assert [h.by for h in halt.in_force(desk)] == [command.PREFLIGHT], "a missing record lifted it"
