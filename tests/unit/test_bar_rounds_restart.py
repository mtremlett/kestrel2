"""The desk's own five-minute buys ask the restart rule after a big fall (RB-1014)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_bar_rounds import _Flip, _quoted  # noqa: F401 - its lines have a quoted spread
from test_running import MON, _desk

from desk import bar_rounds, book, day, day_parts, intraday, kill, running_notes, venues
from desk.book_parts import add, keep_cancelled
from desk.broker import Pretend, Report
from desk.lines import YARDSTICK
from desk.orders import Charges, Order
from desk.store import Bar

TODAY = MON.date()
DAYS = [d for d in venues.sessions("LSE", date(2026, 9, 1), TODAY) if d < TODAY]
#: 300 closes a penny up each, so the S&P 500's pound fund stands over its 200-day average
RISING = [
    Bar(d, *(Decimal(37) + Decimal(n) / 100,) * 4, 10**7)
    for n, d in enumerate(
        [d for d in venues.sessions("LSE", date(2025, 8, 1), TODAY) if d < TODAY][-300:]
    )
]
GOOD = "{} one bad day"  #: the cause written, dated the day of the fall
BAD = "no day at all"
BUY = f"{TODAY:%Y%m%d}-flip-{YARDSTICK.symbol}-0800B"


def _lived(
    root: Path,
    waited: int | None,
    rule: str,
    patch: pytest.MonkeyPatch,
    causes: tuple[str, str] = (GOOD, GOOD),
    before: Callable[[Pretend], object] = lambda _: None,
) -> tuple[list[str], str]:
    """The orders of one rule's first two bars, `waited` sessions after a big fall (None: none),
    its cause as written at each bar, `before` done at the broker first; and the round's words."""
    desk = _desk(root, VUAG=RISING)[0]
    pounds = dict.fromkeys(DAYS, 0)
    if waited is not None:
        pounds |= {DAYS[-waited - 2]: 2_000, DAYS[-waited - 1]: -1_000, DAYS[-waited]: 900}
    free = Charges(*[Decimal(0)] * 5)
    rows = [
        day.Record(d, Decimal(p), free, Decimal(0), (), Decimal(0), 0) for d, p in pounds.items()
    ]
    assert add(root / day.RECORDS, day.HEADER, map(day_parts._row, rows))
    open_ = venues.hours("LSE", TODAY).open
    kill.drill(root, open_)
    broker = Pretend({YARDSTICK: [Bar(TODAY, *(Decimal(40),) * 4, 1)]}, {})
    broker.open(TODAY)
    before(broker)
    zoo = rule.startswith("zoo")
    patch.setattr(intraday, "ZOO_RULES", {rule: _Flip} if zoo else {})
    live = replace(desk, zoo=zoo, rules={} if zoo else {rule: _Flip})
    for minutes, cause in zip((5, 10), causes, strict=True):  #: a buy at the first, then its sale
        if waited is not None:
            (root / day_parts.FALL_CAUSE).write_text(cause.format(DAYS[-waited - 1]), "utf-8")
        at = open_ + timedelta(minutes=minutes)
        bar_rounds._intraday(live, broker, "LSE", at, [])  # type: ignore[arg-type]
    told = " ".join(n.words for n in running_notes.notes(root) if "orders" in n.words)
    return [f.order_id.split("-")[-1] for f in book.fills(root)], told


def test_bar_rounds_buy_asks_the_restart_rule_after_a_big_fall(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    both = ["0800B", "0805S"]
    for what, waited in (("no fall", None), ("day twenty", 20)):
        assert _lived(tmp_path / what, waited, "flip", monkeypatch)[0] == both, what
    #: the machinery test's one share is no buy of the desk's: as on a daily round, never asked
    assert _lived(tmp_path / "zoo", 19, "zoo_flip", monkeypatch)[0] == both
    done, told = _lived(tmp_path / "day nineteen", 19, "flip", monkeypatch)
    assert done == [], "a five-minute buy went nineteen sessions after a big fall"
    assert "restart refused: only 19 of 20 trading days have passed" in told, told


def test_bar_rounds_restart_rule_unread_refuses_a_buy_and_never_a_sale(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    done, told = _lived(tmp_path / "buy", 20, "flip", monkeypatch, (BAD, BAD))
    assert done == [], "a buy went on a restart rule that could not be read"
    assert "0800B: no buy after a big fall, fall_cause.txt must hold one line" in told, told
    #: the same file spoilt once the shares are held: the sale goes
    assert _lived(tmp_path / "sale", 20, "flip", monkeypatch, (GOOD, BAD))[0] == ["0800B", "0805S"]
    #: the index line parked: the rule is not read from its saved closes
    desk = _desk(tmp_path / "buy", VUAG=RISING)[0]
    parked = replace(desk, held=lambda on: (desk.held(on)[0], {"VUAG": "a bad close"}))
    assert "must hold one line" in str(bar_rounds._back(desk, TODAY))
    assert "the S&P 500 cannot be read" in str(bar_rounds._back(parked, TODAY))


def test_bar_rounds_restart_rule_unread_still_asks_after_a_buy_the_broker_has(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def lived(name: str, before: Callable[[Pretend], object]) -> tuple[list[str], str]:
        return _lived(tmp_path / name, 20, "flip", monkeypatch, (BAD, BAD), before)

    #: filled at the broker, not yet in the book: its shares are told and booked, and then sold
    sent = Order(BUY, YARDSTICK, 3, Decimal(40), Decimal(1), Decimal(36), session=TODAY)
    done, told = lived("filled", lambda broker: broker.place(sent))
    assert f"{BUY}, 3 shares done" in told, told
    assert done == ["0800B", "0805S"]

    def cancelled(broker: Pretend) -> None:
        """The buy the desk itself cancelled today, unfilled: its one re-send would be a new buy."""
        broker._reports[BUY] = Report(BUY, (), "cancelled")
        keep_cancelled(tmp_path / "cancelled", [BUY], datetime.now(UTC).date())

    done, told = lived("cancelled", cancelled)
    assert done == [], "a re-sent buy went past a restart rule that could not be read"
    assert "no buy after a big fall, fall_cause.txt must hold one line" in told, told
