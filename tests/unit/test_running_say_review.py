"""A trade closed today is told to him once, as its review line: worst and best while held."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest
from test_running import MON, _desk

from desk import book, gateway, running, running_say
from desk.broker import Fill
from desk.keeper import Stale
from desk.running_notes import Saved
from desk.store_parts import Bar


def unhurried(monkeypatch: pytest.MonkeyPatch) -> None:
    """A step's messages held to no real seconds: a busy PC puts none off to a later step."""
    monkeypatch.setattr(running_say, "DOOR_SECONDS", 600.0)


patient = pytest.fixture(autouse=True)(unhurried)


def _reviews(tmp_path: Path, only_before: bool) -> tuple[list[str], list[str]]:
    """A trade bought Friday and sold Monday, after two evening steps of a desk whose door gives
    each line's whole saved bars, or (only_before) the bars before the day asked, as the real one
    does: the review lines with the held days' lowest low and highest high, and all told."""
    now = MON.replace(hour=19, minute=0)
    today = now.date()
    friday = today - timedelta(days=3)
    root = tmp_path / "desk"
    bars = [
        Bar(friday, Decimal("37.00"), Decimal("37.60"), Decimal("37.10"), Decimal("37.50"), 900),
        Bar(today, Decimal("37.50"), Decimal("38.90"), Decimal("36.20"), Decimal("38.40"), 900),
    ]
    desk, post = _desk(root, IITU=bars)
    given = desk.held

    def before(day: date) -> Saved:
        lines, parked = given(day)
        return {k: [b for b in v if b.day < day] for k, v in lines.items()}, parked

    desk = replace(desk, held=before) if only_before else desk
    for day in (friday, today):
        book.record_rates(root, day, {"GBP": Decimal(1)})
    book._record(
        root,
        [
            Fill("b.01", f"{friday:%Y%m%d}-rsi2-IITU", "IITU", 26, Decimal("37.55"), friday),
            Fill("s.01", f"{now:%Y%m%d}-rsi2-IITU-sale", "IITU", -26, Decimal("38.40"), today),
        ],
    )
    ready = gateway.Known(gateway.State.READY, "ready")
    for hour in (19, 21):  # two evening steps: told once
        running._say(desk, now.replace(hour=hour), ready)
    said = [str(c.args[0]) for c in post.call_args_list]
    return [s for s in said if "IITU" in s and "36.20" in s and "38.90" in s], said


def test_a_trade_closed_today_is_told_once_with_its_worst_and_best_while_held(
    tmp_path: Path,
) -> None:
    review, said = _reviews(tmp_path, only_before=False)
    assert len(review) == 1, f"no single review line of the closed IITU trade among {said}"


def test_a_closed_trade_is_reviewed_by_a_desk_whose_door_gives_only_the_days_before(
    tmp_path: Path,
) -> None:
    """The real price door gives each line's bars before the day asked, as the day's record
    asks for them; a trade closed today is still told once, with the day's own low and high."""
    review, said = _reviews(tmp_path, only_before=True)
    assert len(review) == 1, f"no single review line of the closed IITU trade among {said}"


def test_a_closed_trade_waits_for_its_market_to_shut_and_its_days_bar(tmp_path: Path) -> None:
    root, ready = tmp_path / "desk", gateway.Known(gateway.State.READY, "ready")
    today = MON.date()
    old = Bar(today - timedelta(days=3), Decimal(37), Decimal(38), Decimal(36), Decimal(37), 9)
    new = Bar(today, Decimal(37), Decimal(39), Decimal(36), Decimal(38), 9)
    desk, post = _desk(root, IITU=[old])
    book.record_rates(root, today, {"GBP": Decimal(1)})
    buy = Fill("b.02", "x-rsi2-IITU", "IITU", 26, Decimal("37.55"), old.day)
    book._record(root, [buy, Fill("s.02", "y-rsi2-IITU", "IITU", -26, Decimal(38), today)])
    for hour in (10, 19):  # market open; then shut but today's bar not yet in
        running._say(desk, MON.replace(hour=hour), ready)
    assert not [c for c in post.call_args_list if "closed" in str(c.args[0])]
    desk, post = _desk(root, IITU=[old, new])
    running._say(desk, MON.replace(hour=10), ready)  # the bar is in, the market still open
    running._say(replace(desk, held=Mock(side_effect=Stale("not held"))), MON, ready)  # no closes
    assert not [c for c in post.call_args_list if "closed" in str(c.args[0])]


def told(root: Path, ruled: date, ordered: int | None) -> str:
    """The review of 26 shares bought Friday, decided on ruled, ordered of them asked for."""
    now, ready = MON.replace(hour=19), gateway.Known(gateway.State.READY, "ready")
    today, friday = now.date(), MON.date() - timedelta(days=3)
    d38 = Decimal(38)
    bars = [Bar(on, d38, d38, d38, d38, 900) for on in (friday, today)]

    desk, post = _desk(root, IITU=bars)
    for on in (friday, today):
        book.record_rates(root, on, {"GBP": Decimal(1)})
    bought = f"{ruled:%Y%m%d}-rsi2-IITU"
    if ordered is not None:
        (root / "sizes.csv").write_text(
            "order_id,shares,price,rate,stop,cost,at_risk,counted\n"
            f"{bought},{ordered},37,1,33,962,104,37\n",
            encoding="utf-8",
        )
    sold = f"{friday:%Y%m%d}-rsi2-IITU-sale"
    buy = Fill("b.03", bought, "IITU", 26, Decimal(37), friday)
    book._record(root, [buy, Fill("s.03", sold, "IITU", -26, Decimal(38), today)])
    running._say(desk, now, ready)
    (said,) = [str(c.args[0]) for c in post.call_args_list if "IITU closed" in str(c.args[0])]
    return said


def test_a_closed_trades_review_says_whether_its_days_and_size_were_kept(tmp_path: Path) -> None:
    """RB-795: a winner bought a day after its rule said is told as broken, one bought at fewer
    shares than its order too, and a trade that followed its rule as kept."""
    thursday = MON.date() - timedelta(days=4)
    late = told(tmp_path / "late", thursday - timedelta(days=1), 26)
    assert "broken" in late and "entered late" in late, late
    small = told(tmp_path / "small", thursday, 30)
    assert "broken" in small and "wrong size" in small, small
    kept = told(tmp_path / "kept", thursday, 26)
    assert "rules kept" in kept and "broken" not in kept, kept
    unknown = told(tmp_path / "unknown", thursday, None)
    assert "not known" in unknown and "rules kept" not in unknown, unknown
