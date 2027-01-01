"""card_same's own command: the frozen rows kept to a file, and two files compared."""

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from desk.store import Bar
from lab import card_board, card_freeze, card_same, history_bars, universe

SEAL = history_bars.SEALED_TO
DAYS = (SEAL - timedelta(2), SEAL - timedelta(1), SEAL, SEAL + timedelta(1))


def _bar(day: date, price: str) -> Bar:
    p = Decimal(price)
    return Bar(day, p, p, p, p, 1000)


def test_lab_card_same_command_keeps_the_frozen_rows_and_compares_two_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    command = getattr(card_same, "main", None)
    assert command, "card_same has no command: nothing builds the frozen rows or writes a record"
    frozen = tmp_path / "frozen.toml"
    frozen.write_text('[rows]\ng1 = "m"\ng2 = "m"\n', encoding="utf-8")
    monkeypatch.setattr(card_freeze, "FROZEN_ROWS", frozen)
    moved, price = [""], ["100"]

    def door(_line: object) -> list[Bar]:
        return [_bar(day, price[0]) for day in DAYS[:3]]

    def read(name: str, asked: card_board.Door) -> SimpleNamespace:
        for _ in range(1 + (name == moved[0])):  # a changed row may ask for a line again
            asked(universe.UNIVERSE[0])
        decided = np.zeros((len(DAYS), 2), dtype=np.int64)
        if name == moved[0]:
            decided[1, 0] = 1_000_000
        return SimpleNamespace(whole=None, days=DAYS, decided=decided)

    monkeypatch.setattr(card_board, "read", read)
    before, after, other = (tmp_path / n for n in ("before.txt", "after.txt", "other.txt"))
    assert command(["keep", str(before)], door) == 0
    moved[0] = "g2"
    assert command(["keep", str(after)], door) == 0
    text = before.read_text(encoding="utf-8")
    assert f"g1 {SEAL.isoformat()} " in text and DAYS[3].isoformat() not in text, text
    capsys.readouterr()
    assert command(["compare", str(before), str(after)], door) == 0
    said = capsys.readouterr().out
    assert "g1: the same" in said and f"g2: moved from {DAYS[1]}" in said, said
    price[0] = "101"
    assert command(["keep", str(other)], door) == 0
    assert command(["compare", str(before), str(other)], door) == 1
    assert "bars differ" in capsys.readouterr().out


def test_lab_card_same_command_names_a_waiting_row_and_refuses_a_missing_history(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    frozen = tmp_path / "frozen.toml"
    frozen.write_text('[rows]\ng1 = "m"\ng2 = "m"\n', encoding="utf-8")
    monkeypatch.setattr(card_freeze, "FROZEN_ROWS", frozen)
    shape = np.zeros((len(DAYS), 2), dtype=np.int64)

    waiting = ["g2"]

    def read(name: str, _asked: card_board.Door) -> SimpleNamespace:
        if name in waiting:
            raise card_board.Waits("WAITS DATA, g2 is not held")
        whole = SimpleNamespace(days=DAYS[:2], decided=shape[:2])
        return SimpleNamespace(whole=whole, days=DAYS, decided=shape)

    monkeypatch.setattr(card_board, "read", read)
    out = tmp_path / "kept.txt"
    assert card_same.main(["keep", str(out)], lambda _line: []) == 0
    assert "g2: WAITS DATA, g2 is not held" in capsys.readouterr().out
    text = out.read_text(encoding="utf-8")
    assert "g2 " not in text and f"g1 {SEAL.isoformat()} " not in text, text
    waiting.append("g1")
    assert card_same.main(["keep", str(none := tmp_path / "none.txt")], lambda _line: []) == 1
    assert "no row was read" in capsys.readouterr().out and not none.exists()
    assert card_same.main(["keep", str(out)], env={"KESTREL2_DATA": str(tmp_path)}) == 1
    assert "could not tell" in capsys.readouterr().out
