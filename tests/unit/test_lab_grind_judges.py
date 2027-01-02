"""The search's daily command judges what it kept (RB-829)."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pytest

from desk.store import Bar
from lab import grid_queue, grind, known_answers


def test_the_search_command_puts_its_own_finds_on_the_ladders_waiting_list(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A planted find joins the list once by the daily command alone; a file that cannot be
    judged is named and the command ends red. The walk itself is stood in."""
    from test_lab_grid_queue import FAMILY, _days, _plant

    flat = Decimal(100)
    held = [Bar(d, flat, flat, flat, flat, 1000) for d in _days(1500)]
    monkeypatch.setattr("lab.history_bars.Daily", lambda *_, **__: lambda _line: held)
    monkeypatch.setattr(known_answers, "quiet", lambda: None)
    monkeypatch.setattr(grind, "walk", lambda *_, **__: "the day's walk")
    _plant(tmp_path / "grind", held)
    odd = tmp_path / "grind" / f"{FAMILY}-LSE-ISF.jsonl"
    odd.write_text(json.dumps("written for other bars") + "\n", encoding="utf-8")
    env = {"KESTREL2_DATA": str(tmp_path)}
    find = grid_queue.Entry(FAMILY, (21,), "LSE-VUSA", "daily", "fixed", 15)

    for code in (1, 0):
        assert grind.main(["40", "ema_cross"], env) == code
        said = capsys.readouterr().out
        assert (odd.name in said) is bool(code) and "1 find" in said
        assert grid_queue.waiting(tmp_path / grid_queue.WAITING_FILE) == (find,)
        odd.unlink(missing_ok=True)
