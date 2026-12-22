"""The pre-flight on a morning the price store is busy."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock

import pytest
from test_running import MON, _desk

from desk import audit, command, halt
from desk.bars_parts import StoreWait


def test_a_price_store_held_by_another_job_is_named_not_ready_and_the_line_is_still_kept(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = tmp_path / "desk"
    root.mkdir()
    fine = Mock(return_value="fine")
    probes = ("_phone", "_email", "_knock", "_switch", "_account", "_pound", "_tested", "_code")
    for probe in (*probes, "_fresh"):
        monkeypatch.setattr(command, probe, fine, raising=False)
    for check in ("whole", "canary"):
        monkeypatch.setattr(audit, check, fine)
    busy = Mock(side_effect=StoreWait("waited 5.0 seconds: database is locked"))
    desk = replace(_desk(root)[0], held=busy)

    good, line = command.preflight(desk, {}, MON)

    assert not good and "NOT READY" in line and "NO-GO" not in line, line
    assert "prices: StoreWait" in line and "database is locked" in line, line
    assert "the order test: fine" in line, "a probe behind the busy store was not asked"
    assert halt.in_force(root) == (), "a busy store is no reason to halt buying"
    assert line in (root / command.PREFLIGHTS).read_text(encoding="utf-8")
