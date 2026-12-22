"""The morning pre-flight clears what an order test left resting, through the desk step's own
clear-up, before it reads the paper account, and names each order it cleared."""

from __future__ import annotations

import csv
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
import test_command as tc

from desk import clearance, command, conformance_tape, halt, paper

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


def test_only_a_clean_order_test_on_the_ledger_counts_and_a_failed_one_halts_buying(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Fri 18 Dec 16:20 London's order test failed at its limit's cancel and left its file; the
    pre-flight took the file as the day's order test done. Only a run the order tests' one
    ledger has as done clean since the last trading day counts."""
    tc._world(monkeypatch)
    runs, desk = tmp_path / "conformance", tmp_path / "desk"
    runs.mkdir()
    desk.mkdir()
    (desk / "deep.record").write_text("SIMCITY GREEN, 2026-11-15 23:20 UTC.\n", encoding="utf-8")
    (tmp_path / "quality.record").write_text("green at 2026-11-16T06:45Z\n", encoding="utf-8")
    (runs / "trades-london-20261113-1620.csv").write_text("at,step\n", encoding="utf-8")
    steps = "steps done on VUSA, each recorded beside the pretend broker's."
    failed = f"CONFORMANCE london: 3 of 8 {steps} FAILED: a limit that cannot fill: not gone."

    def keep(at: str, market: str, said: str) -> None:
        fresh = not (runs / conformance_tape.LEDGER).exists()
        with (runs / conformance_tape.LEDGER).open("a", newline="", encoding="utf-8") as kept:
            csv.writer(kept).writerows([conformance_tape.HEAD] * fresh + [(at, market, said)])

    keep("2026-11-13T16:20:52+00:00", "london", failed)
    assert conformance_tape.streaks(runs)["london"].clean == 0, "the planted failed run read clean"
    assert tc._run(tmp_path, tc.MON, "--preflight", **tc.KEYS) == 1, "a failed order test: READY"
    said = capsys.readouterr().out
    assert "NO-GO" in said and f"{command.ORDER_TEST}: " in said.partition(" Ready: ")[0], said
    assert [h.by for h in halt.in_force(desk)] == [command.PREFLIGHT]
    (runs / "trades-us-20261113-1631.csv").write_text("at,step\n", encoding="utf-8")
    keep("2026-11-13T16:31:40+00:00", "us", f"CONFORMANCE us: 8 of 8 {steps}")
    assert conformance_tape.streaks(runs)["us"].clean == 1, "the planted clean run read as a fault"
    assert tc._run(tmp_path, tc.MON, "--preflight", **tc.KEYS) == 0, capsys.readouterr().out
    assert not halt.in_force(desk), "a clean run since the last trading day left the halt on"
