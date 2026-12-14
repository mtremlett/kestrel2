"""A run does not begin on a gateway slow to answer its first read."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest
from test_conformance import (
    MON,
    _reference_lines_outside_lines,  # noqa: F401 - the module's autouse fixture, in force here too
    _world,
)

from desk import book, conformance, paper


def _run_taking(seconds: int, root: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[int, int]:
    """The run's exit code and the orders sent, the first account read taking `seconds`."""
    broker, moment, read = _world(monkeypatch), [MON], paper.whole

    def slow(door: paper.Door) -> paper.Account:
        moment[0] = MON + timedelta(seconds=seconds)
        return read(door)

    monkeypatch.setattr(paper, "whole", slow)
    clock = lambda: moment[0]  # noqa: E731 - the run's moving clock
    code = conformance.main(["--conformance", "london"], {"KESTREL2_DATA": str(root)}, clock)
    return code, len(broker.submitted())


def test_a_run_on_a_gateway_slow_to_answer_its_first_read_sends_nothing_and_leaves_the_switch_off(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run_taking(12, tmp_path, monkeypatch) == (1, 0)
    said = capsys.readouterr().out
    assert "NOT BEGUN, nothing sent" in said
    assert "12 seconds" in said
    assert not book.killed(tmp_path / "conformance")
    assert _run_taking(2, tmp_path, monkeypatch)[0] == 0
