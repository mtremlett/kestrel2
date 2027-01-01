"""card_same: a row switched to another fund at the same weight is told as moved."""

from pathlib import Path

import pytest
from test_lab_card_board import ROW, Store

from desk.lines import TAG
from lab import card_freeze, card_rows, card_same


def test_lab_card_same_funds_a_row_switched_to_another_fund_at_one_weight_has_moved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Three made-up rows decide alike, off SPY's closes, each holding one fund: g1 gold, g2
    bonds, g3 gold and then bonds. Both funds are always read, so the bars served are the same."""
    (rows := tmp_path / "rows").mkdir()
    for module in (card_rows, card_freeze):
        monkeypatch.setattr(module, "CARDS", rows)
    monkeypatch.setattr(card_freeze, "FROZEN_ROWS", tmp_path / "frozen.toml")
    card_freeze.FROZEN_ROWS.write_text('[rows]\ng1 = "m"\ng2 = "m"\ng3 = "m"\n', "utf-8")
    store = Store()
    for tail in ("", TAG):
        store.held["TLT" + tail] = store.held["GLD" + tail]

    def keep(name: str, third: str) -> Path:
        for row, fund in (("g1", "GLD"), ("g2", "TLT"), ("g3", third)):
            text = ROW.format(fund=fund, fill="same_close", more='signal = "SPY"')
            (rows / f"{row}.toml").write_text(text, "utf-8")
        assert card_same.main(["keep", str(tmp_path / name)], store) == 0
        return tmp_path / name

    before, again, after = keep("a.txt", "GLD"), keep("b.txt", "GLD"), keep("c.txt", "TLT")
    capsys.readouterr()
    assert card_same.main(["compare", str(before), str(again)]) == 0
    assert capsys.readouterr().out.count("the same") == 3, "nothing changed, yet a row has moved"
    assert card_same.main(["compare", str(before), str(after)]) == 0
    said = capsys.readouterr().out
    assert "g1: the same" in said and "g2: the same" in said, said
    assert "g3: moved from 2001-" in said and "a new try" in said, said
