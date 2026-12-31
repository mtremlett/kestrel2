"""A strategy the ladder's KILLED file names buys nothing on the incubation's side either, asked of
the round itself (R-RUNGS-7, STR-17, LAD-11); what it holds is still sold by its own rule."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_reports import IITU
from test_running import _desk

from desk import book, day, halt, incubation, rounds, strategy, venues
from desk.broker import Pretend
from desk.store import Bar
from desk.strategy import Action, Decision

LAST, EVE, TODAY = venues.sessions("LSE", date(2026, 11, 9), date(2026, 11, 17))[-3:]
RULE = "rsi2_pullback"


def _lived(root: Path, days: dict[date, Action], killed: dict[date, str]) -> Pretend:
    """London's round of each day, the one incubating rule deciding so, KILLED naming those."""
    forty = Decimal(40)
    bars = [
        Bar(on, forty, forty + 1, forty - 1, forty, 10**7)
        for on in venues.sessions("LSE", date(2026, 9, 1), TODAY)
    ]
    broker = Pretend({IITU: bars}, {})
    for on, action in days.items():
        broker.open(on)
        desk = _desk(root, IITU=[b for b in bars if b.day < on])[0]
        (root / incubation.INCUBATE_ON).write_text(f"{RULE} IITU\n", encoding="utf-8")
        (root / rounds.KILLED_ON).write_text(killed.get(on, ""), encoding="utf-8")
        before = max(b.day for b in bars if b.day < on)
        with pytest.MonkeyPatch.context() as patch:
            decided = Decision(RULE, "IITU", before, action)
            patch.setattr(strategy, "_run", lambda *_, d=decided: (d,))
            patch.setattr(day, "_decide", lambda *_: ())
            now = venues.hours("LSE", on).open + timedelta(hours=1)
            rounds._round(desk, broker, "LSE", now)  # type: ignore[arg-type]
    return broker


def test_a_killed_strategy_buys_nothing_on_the_incubations_side_and_still_sells(
    tmp_path: Path,
) -> None:
    name = f"{EVE:%Y%m%d}-inc_{RULE}-IITU"
    free = _lived(tmp_path / "free", {TODAY: Action.BUY}, {TODAY: "williams_r\n"})
    assert free.submitted() == (name,), "another strategy killed: this one buys as today"

    root = tmp_path / "killed"
    barred = _lived(root, {TODAY: Action.BUY}, {TODAY: f"{RULE}\n"})
    assert barred.submitted() == (), "a killed strategy's buy reached the broker"
    listed = [b.reason for k in halt.morning(root, TODAY).values() for b in k if b.order_id == name]
    assert listed and "kill" in listed[0], f"the morning's list does not say why: {listed}"

    root = tmp_path / "sells"
    both = {EVE: Action.BUY, TODAY: Action.SELL}
    sold = _lived(root, both, {TODAY: f"{RULE}\n"})
    assert sold.submitted() == (f"{LAST:%Y%m%d}-inc_{RULE}-IITU", name)
    assert book.positions(root) == {}, "a killed strategy keeps what it bought"
