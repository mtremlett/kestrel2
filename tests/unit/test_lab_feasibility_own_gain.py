"""RB-1266: the A-GATE's range is set against the frozen list's own gain, never the whole desk's."""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

from desk import book, day, keeper, streak
from desk.balanced import BALANCED_LINES, BALANCED_WORD
from desk.command import CAPITAL
from desk.lines import TRADED, Line
from desk.store import Bar
from lab import feasibility, judge_pot

BOUGHT, EVE = date(2026, 11, 5), date(2026, 11, 6)
SIXTY = (date(2026, 11, 9), date(2026, 11, 10), date(2026, 11, 11))  #: stands for the sixty
HELD = next(x for x in BALANCED_LINES if x.currency == "GBP")
OTHER = next(x for x in TRADED if x.currency == "GBP" and x not in BALANCED_LINES)
SHARES = int(CAPITAL / 200)  #: half the capital at 100 pounds a share


def test_another_lines_loss_leaves_the_holdings_answer_as_it_was(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A holding bought at 90 before the sixty and worth 100 then 104 made two per cent of the
    capital, whatever the desk's other line lost; its own fall, or a close not kept, is seen."""
    root = tmp_path / "desk"
    root.mkdir()
    rows = ["execution_id,order_id,symbol,quantity,price,day"]
    for n, (word, line) in enumerate(((BALANCED_WORD, HELD), ("rsi2_pullback", OTHER))):
        order = f"{BOUGHT:%Y%m%d}-{word}-{line.symbol}"
        rows.append(f"{n},{order},{line.symbol},{SHARES},90,{BOUGHT}")
    (root / "ledger.csv").write_text("\n".join(rows) + "\n", "utf-8")
    for on in (BOUGHT, EVE, *SIXTY):
        book.record_rates(root, on, {"GBP": Decimal(1)})
    cost = {"verdict": "within", "through": str(SIXTY[-1])}
    (root / "fill_costs_pot.json").write_text(json.dumps(cost), "utf-8")
    judge_pot.freeze(tmp_path, [BALANCED_WORD], BOUGHT)
    monkeypatch.setattr(day, "records", lambda _root: [])
    feasibility.write_range(tmp_path, "1", "5", EVE)

    def fourth(closes: Sequence[int], desk: int) -> feasibility.Criterion:
        """The criterion with the holding at these closes and the desk's profit in per cent."""

        def saved(
            _home: Path, before: date, lines: Sequence[Line]
        ) -> tuple[dict[Line, tuple[Bar, ...]], frozenset[str]]:
            out = {}
            for line in lines:
                worth = closes if line == HELD else [100, 60, 30, 10]
                bars = [
                    Bar(on, *(Decimal(p),) * 4, 1000)
                    for on, p in zip((EVE, *SIXTY), worth, strict=False)
                ]
                out[line] = tuple(b for b in bars if b.day < before)
            return out, frozenset()

        monkeypatch.setattr(keeper, "saved", saved)
        whole = [SimpleNamespace(day=on, profit=CAPITAL * desk / 300) for on in SIXTY]
        monkeypatch.setattr(day, "records", lambda _root: whole)
        monkeypatch.setattr(streak, "count", lambda _rows: streak.Streak(70, None, 3, 3, True))
        return feasibility.gate_now(tmp_path, SIXTY[-1]).criteria[3]

    own = fourth([100, 101, 103, 104], -43)
    assert own.met, own.why
    assert "gain 2.0000" in own.why
    assert fourth([100, 101, 103, 104], 90) == own, "the desk's whole profit moved the answer"
    fell = fourth([100, 99, 95, 90], 2)
    assert not fell.met and "gain -5.0000" in fell.why, "the desk's profit hid the holding's fall"
    unread = fourth([100, 101, 103], 2)
    assert not unread.met and HELD.symbol in unread.why, "a close not kept was guessed"
    sale = f"2,{SIXTY[1]:%Y%m%d}-{BALANCED_WORD}-{HELD.symbol},{HELD.symbol},-{SHARES},110"
    (root / "ledger.csv").write_text("\n".join([*rows, f"{sale},{SIXTY[1]}"]) + "\n", "utf-8")
    sold = fourth([100], 0)  #: nothing held at the end: 110 less 100, less the sale's cost
    assert sold.met and "gain 4." in sold.why, sold.why
    abroad = next(x for x in BALANCED_LINES if x.currency == "USD")
    book.record_rates(root, EVE, {"USD": Decimal("0.8")})
    buy = f"3,{BOUGHT:%Y%m%d}-{BALANCED_WORD}-{abroad.symbol},{abroad.symbol},1,90,{BOUGHT}"
    (root / "ledger.csv").write_text("\n".join([*rows, buy]) + "\n", "utf-8")
    unrated = fourth([100, 101, 103, 104], 0)
    assert not unrated.met and f"{SIXTY[-1]}, for {abroad.symbol}" in unrated.why, unrated.why
