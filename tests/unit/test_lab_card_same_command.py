"""card_same's own command: the frozen rows kept to a file, and two files compared."""

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from numpy.typing import NDArray
from test_lab_card_board import ROW

from desk.store import Bar
from lab import card_board, card_freeze, card_rows, card_same, history_bars, universe

SEAL = history_bars.SEALED_TO
DAYS = (SEAL - timedelta(2), SEAL - timedelta(1), SEAL, SEAL + timedelta(1))


def _rows(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Made-up rows g1 and g2, each holding GLD: each decides three columns, SPY, GLD, SHY."""
    (folder := tmp_path / "rows").mkdir()
    monkeypatch.setattr(card_rows, "CARDS", folder)
    for name in ("g1", "g2"):
        text = ROW.format(fund="GLD", fill="same_close", more='signal = "SPY"')
        (folder / f"{name}.toml").write_text(text, "utf-8")


def _trades(days: tuple[date, ...], decided: NDArray[np.int64]) -> SimpleNamespace:
    """A row's whole as `card_board.read` hands it back: prices, fills and warm-up too."""
    closes = np.full(decided.shape, 10_000, dtype=np.int64)  #: pence, the same each day
    return SimpleNamespace(
        whole=None, days=days, decided=decided, closes=closes, same_close=True, how=None, warm=1
    )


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
    _rows(tmp_path, monkeypatch)
    moved, price = [""], ["100"]

    def door(_line: object) -> list[Bar]:
        return [_bar(day, price[0]) for day in DAYS[:3]]

    def read(name: str, asked: card_board.Door) -> SimpleNamespace:
        for _ in range(1 + (name == moved[0])):  # a changed row may ask for a line again
            asked(universe.UNIVERSE[0])
        decided = np.zeros((len(DAYS), 3), dtype=np.int64)
        if name == moved[0]:
            decided[1, 0] = 1_000_000
        return _trades(DAYS, decided)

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
    _rows(tmp_path, monkeypatch)
    shape = np.zeros((len(DAYS), 3), dtype=np.int64)

    waiting = ["g2"]

    def read(name: str, _asked: card_board.Door) -> SimpleNamespace:
        if name in waiting:
            raise card_board.Waits("WAITS DATA, g2 is not held")
        fed = _trades(DAYS, shape)
        fed.whole = _trades(DAYS[:2], shape[:2])
        return fed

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


def test_lab_card_same_command_refuses_names_that_are_not_the_columns(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A row with three fund names but two columns of holdings stops with a plain error, and no
    record is written."""
    frozen = tmp_path / "frozen.toml"
    frozen.write_text('[rows]\ng1 = "m"\n', encoding="utf-8")
    monkeypatch.setattr(card_freeze, "FROZEN_ROWS", frozen)
    _rows(tmp_path, monkeypatch)
    short = _trades(DAYS, np.zeros((len(DAYS), 2), np.int64))
    monkeypatch.setattr(card_board, "read", lambda _name, _asked: short)
    out = tmp_path / "kept.txt"
    assert card_same.main(["keep", str(out)], lambda _line: []) == 1
    assert "3 fund names for 2 columns" in capsys.readouterr().out and not out.exists()
