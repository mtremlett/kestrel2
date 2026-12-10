"""day.trade hands its door to his phone to every send, so a place the broker disagrees with
(R-PAPER-11) reaches him."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from test_day import ARCHIVE, DAYS

from desk import book, day
from desk.broker import Pretend
from desk.halt import Blocker
from desk.lines import Line
from desk.orders import Settings


def test_every_send_of_the_day_carries_the_door(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    doors: list[object] = []

    def send(*args: object) -> book.Sent:
        doors.append(args[4])
        return book.Sent("x", 0, None, None)

    monkeypatch.setattr(book, "send", send)
    on, tell, broker = DAYS[21], print, Pretend(ARCHIVE, {})
    broker.open(on)
    before = {line: tuple(b for b in bars if b.day < on) for line, bars in ARCHIVE.items()}
    day.trade(tmp_path, before, broker, Settings(Decimal(10_000)), on, {"GBP": Decimal(1)}, tell)
    assert doors and all(door is tell for door in doors)


def test_records_kept_before_currency_and_interest_are_read_not_refused(tmp_path: Path) -> None:
    """The live desk's records.csv of 16 November, written before the FX columns: Charges' own
    'currency' column stays in its place and the record reads (London NO-GO, 23 Nov 05:30)."""
    names = "day,profit,commission,spread,slippage,currency,uk_taxes,market,worth,counted,heat"
    first = "2026-11-16,-35.95,3.76,1.85,1.85,0.55,0.00,-36.26,3675.63,2,163.15,,0"
    (tmp_path / day.RECORDS).write_text(f"{names},halted,stopped,differ\n{first}\n", "utf-8")
    (kept,) = day.records(tmp_path)
    assert (kept.day, kept.profit) == (date(2026, 11, 16), Decimal("-35.95"))
    assert kept.costs.currency == Decimal("0.55"), "Charges' currency moved or lost"


def test_one_home_gives_each_buy_refusal_or_none(tmp_path: Path) -> None:
    """R-RUNNER-445: an ISA-no line, a hand-parked line and a held line each get their refusal."""
    line = Line("A", "LSE", "GBP", 1)
    (tmp_path / "parked.csv").write_text("symbol,who,why\nB,him,a test\n", encoding="utf-8")
    no_isa = day.refusal(tmp_path, "n", replace(line, isa=False), {})
    assert no_isa and no_isa[1] is Blocker.GATE and "ISA" in no_isa[0]
    assert (hand := day.refusal(tmp_path, "n", replace(line, symbol="B"), {}))
    assert hand[1] is Blocker.GATE and "parked by hand" in hand[0]
    assert (held := day.refusal(tmp_path, "n", line, {"A": 5})) and held[1] is Blocker.HELD
    assert day.refusal(tmp_path, "n", line, {}) is None
