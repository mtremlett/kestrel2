"""A killed order test's leftover file is not that day's order test done."""

from datetime import date
from pathlib import Path

import pytest

from desk import command, conformance_tape


def test_an_order_test_with_no_end_mark_is_not_counted_as_done(tmp_path: Path) -> None:
    runs = tmp_path / command.RECORD_HOMES["trades"]
    runs.mkdir()
    tape = runs / "trades-london-20261113-1005.csv"
    tape.write_text("at,step\n", encoding="utf-8")
    with pytest.raises(ValueError, match="no conformance run on record"):
        command._tested(tmp_path / "desk", date(2026, 11, 16))
    conformance_tape.tape_end(tape).write_text("code", encoding="utf-8")
    assert "3 days old" in command._tested(tmp_path / "desk", date(2026, 11, 16))
