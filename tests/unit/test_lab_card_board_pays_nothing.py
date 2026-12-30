"""A London fund that pays nothing is read with its dividends in as it trades (RB-1219)."""

from pathlib import Path

import pytest
import test_lab_card_board as board

from lab import card_board, card_freeze, card_rows


def test_a_london_fund_that_pays_nothing_is_answered_from_its_traded_prices(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for module in (card_rows, card_freeze):
        monkeypatch.setattr(module, "CARDS", tmp_path)
    monkeypatch.setattr(card_freeze, "FROZEN_ROWS", tmp_path / "frozen" / "rows.txt")
    (tmp_path / "frozen").mkdir()
    held = board.Store()
    board._london(held)
    held.held["SGLN"] = held.held["VUSA"]
    held.held["ISF"] = held.held.pop("VUSA")
    del held.held["VUSA-ADJUSTED"]
    board._write(tmp_path, "l1", fund="SGLN", fill="next_open")
    board._write(tmp_path, "l2", fund="ISF", fill="next_open")

    fed = card_board.read("l1", held)

    own = {bar.day: round(bar.close * 100) for bar in held.held["SGLN"]}
    assert [int(close) for close in fed.closes[:, 1]] == [own[day] for day in fed.days]
    with pytest.raises(card_board.Waits, match="ISF with its dividends in is not held"):
        card_board.read("l2", held)
