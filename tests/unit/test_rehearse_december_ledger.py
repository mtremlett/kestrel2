"""December's ledger faults, lived through the desk's own step on the stall scenes' broker."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_balanced import quiet
from test_rehearse_stalls import scripted
from test_running import DIP, ID, MON, _desk

from desk import book, day_parts, rehearse
from desk.orders import Charges


def test_a_ledger_sold_short_and_a_day_with_no_profit_are_told_and_the_other_line_still_trades(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """8 Dec: the ledger sold one AAPL more than it bought. 18 Dec: Friday's profit is unknown."""
    scripted(monkeypatch, accepts=ID, fills=False)
    short, _ = _desk(tmp_path / "short", IITU=DIP, AAPL=DIP, SMGB=DIP)
    made = (("X1", 1), ("X2", -2))
    rows = "".join(f"{x},20261112-rsi2_pullback-AAPL,AAPL,{n},40,2026-11-12\n" for x, n in made)
    (short.root / book.LEDGER).write_text(",".join(book.COLUMNS) + "\n" + rows, encoding="utf-8")
    quiet(short.root, MON.date())
    lived = rehearse.lived(short, MON, MON + timedelta(minutes=5))
    told = "\n".join(lived.told)
    assert lived.faults == () and lived.sent == (ID,), "the short line cost the round or a buy"
    assert "AAPL STK USD: the broker holds 0, the desk's book -1" in told, told

    unknown, _ = _desk(tmp_path / "unknown", IITU=DIP, AAPL=DIP, SMGB=DIP)
    friday, none = MON.date() - timedelta(days=3), Decimal(0)
    lost = day_parts.Record(friday, None, Charges(*[none] * 5), none, ("AAPL",), none, 0)
    book._write(unknown.root / day_parts.RECORDS, [day_parts.HEADER, day_parts._row(lost)])
    lived = rehearse.lived(unknown, MON, MON + timedelta(minutes=5))
    told = "\n".join(lived.told)
    assert lived.faults == () and lived.sent == (ID,), "an unknown loss cost the round or a buy"
    assert "loss limit cannot be judged" in told and str(friday) in told, told

    me = (
        "test_a_ledger_sold_short_and_a_day_with_no_profit_are_told_and_the_other_line_still_trades"
    )
    here = f"tests/unit/{Path(__file__).name}::{me}"
    named = {fault.number for fault in rehearse.DECEMBER if fault.scene == here}
    assert named == {7, 10}, "the rehearsals' count does not name this scene for both faults"
