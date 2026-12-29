"""RB-1122: the one trade manager stands on the trading side, and the ladder uses it there."""

from pathlib import Path

import pytest
from test_lab_trade_manager import CASES, _door

from lab import share_exits


def test_the_share_command_trades_by_the_one_manager_on_the_trading_side(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The command's trade is as before, and its rules come from desk/, never a copy in lab/."""
    rows, wants = CASES["price paid"]
    assert share_exits.main(["ZZZ", "3", "0.08", "100", "0.5", "3", "3"], _door(rows)) == 0
    told = capsys.readouterr().out.splitlines()[: len(wants)]
    assert [line.removesuffix(" pounds before costs") for line in told] == wants
    used = {vars(share_exits)[name].__module__ for name in ("sales", "sized", "sold_at", "Plan")}
    assert used == {"desk.trade_manager"}, f"the ladder's trade rules come from {used}"
    lab = Path(share_exits.__file__).parent
    assert not (lab / "trade_manager.py").exists(), "a second home is left in lab/"
