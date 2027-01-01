"""The four-line holding asks the restart rule after a big fall before it buys (RB-1014)."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from test_balanced import EVE, FOUR, IDS, LINE, OPEN, RATES, ROOM, SWINGS, _planted, quiet

from desk import balanced, book, day, day_parts, halt, venues
from desk.book_parts import add
from desk.broker import Pretend
from desk.halt import Blocker
from desk.orders import Charges, Order, Settings, stop_under
from desk.store import Bar


def _after_a_fall(
    root: Path, waited: int, cause: str, **owns: int
) -> tuple[Pretend, list[book.Sent]]:
    """The holding's round on a month's first session, its book fallen past the limit `waited`
    whole London sessions before and most of it won back, the S&P 500 fund over its average and
    these shares bought by the holding the session before; the round's answers."""
    root.mkdir()
    before = [d for d in venues.sessions("LSE", date(2026, 11, 2), OPEN) if d < OPEN]
    high, fell, up = before[-waited - 2], before[-waited - 1], before[-waited]
    free = Charges(*[Decimal(0)] * 5)
    made = ((high, 50_000), (fell, -40_000), (up, 30_000))
    rows = [day.Record(d, Decimal(p), free, Decimal(0), (), Decimal(0), 0) for d, p in made]
    assert add(root / day.RECORDS, day.HEADER, map(day_parts._row, rows))
    quiet(root, OPEN)
    if cause:
        (root / day_parts.FALL_CAUSE).write_text(cause.format(fell=fell), "utf-8")
    prices = _planted()
    fund = next(line for line in prices if line.symbol == "VUAG")
    for n, b in enumerate(prices[fund][:-1]):  #: a steady climb, its last close over its average
        c = (b.close * (1 + Decimal(n) / 500)).quantize(Decimal("0.01"))
        prices[fund][n] = Bar(b.day, c, c, c, c, b.volume)
    prices[fund][-1] = Bar(OPEN, c, c, c, c, 10**7)
    broker, sent = Pretend(prices, {}), list[book.Sent]()
    for on in (EVE, OPEN):
        book.record_rates(root, on, RATES)
    broker.open(EVE)
    for symbol, shares in owns.items():
        line = LINE[symbol]
        at = next(b.close for b in prices[line] if b.day == EVE)
        name, stop = f"20261230-balanced-{symbol}", stop_under(line, at)
        order = Order(name, line, shares, at, RATES[line.currency], stop, session=EVE)
        wide = Settings(ROOM.capital * 10)
        assert book.send(root, broker, order, wide).filled == shares
    broker.open(OPEN)
    saved = {line: [b for b in bars if b.day < OPEN] for line, bars in prices.items()}
    balanced.trade(root, broker, (OPEN, None), saved, RATES, sent, ROOM)
    return broker, sent


def test_balanced_buys_wait_for_the_restart_rule_on_day_nineteen_and_go_on_day_twenty(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for symbol, swing in zip(FOUR, (0.15, 0.2, 0.2, 0.25), strict=True):
        monkeypatch.setitem(SWINGS, symbol, swing)  #: no line past the one-market cap
    real, ages = book.send, list[object]()

    def send(*args: Any, **named: Any) -> book.Sent:
        ages.append(getattr(args[2], "aged", None))
        return real(*args, **named)

    monkeypatch.setattr(book, "send", send)
    why = "{fell} one bad week\n"
    ready, went = _after_a_fall(tmp_path / "twenty", 20, why)
    priced = list(ages)
    assert [s.order_id for s in went if s.filled] == list(IDS.values()), went
    assert sorted(ready.submitted()) == sorted(IDS.values())
    for what, waited, cause, words in (
        ("day 19", 19, why, "restart refused: only 19 of 20 trading days have passed"),
        ("no cause", 20, "", "restart refused: the cause of the fall is not written down"),
        ("unread", 20, "a bad week\n", "no buy after a big fall, fall_cause.txt must hold"),
    ):
        root = tmp_path / what
        broker, sent = _after_a_fall(root, waited, cause)
        assert broker.submitted() == (), f"{what}: the holding bought after a big fall: {sent}"
        listed = {b.order_id: b.reason for b in halt.morning(root, OPEN)[Blocker.GATE]}
        assert set(listed) == set(IDS.values()), listed
        assert all(i in r and words in r for i, r in listed.items()), listed
    held = {"VUAG": 1_500, "SGLN": 50}  #: one far over its aim, one far under it
    rule, read = day_parts.restart, list[object]()

    def asked(*args: Any) -> Any:
        read.append(args)
        return rule(*args)

    monkeypatch.setattr(balanced, "restart", asked)
    for n, (cause, words) in enumerate(((why, "restart refused"), ("a bad week", "must hold"))):
        reset, answers = _after_a_fall(root := tmp_path / f"month{n}", 19, cause, **held)
        by_line = {s.order_id.split("-")[2]: s for s in answers}
        assert by_line["VUAG"].filled > 0 and by_line["VUAG"].blocker is None, "a sale is held"
        shares = book.positions(root)
        assert 0 < shares["VUAG"] < 1_500 and shares["SGLN"] == 50, f"the top-up went: {answers}"
        assert set(reset.submitted()[2:]) == {IDS["VUAG"]}, reset.submitted()
        assert words in str(by_line["SGLN"].reason), by_line["SGLN"]
        assert len(read) == n + 1, "the rule is read once a round, by both buyers"
    #: each buy says how old its price is: the last close, no whole session missed since
    one = timedelta(days=1)
    assert priced == [(timedelta(0), one)] * 4, priced
    #: a Thursday's close on the Tuesday after New Year's Day: London missed the Monday alone
    assert day_parts.closed_age(LINE["VUAG"], EVE, date(2027, 1, 5)) == (one, one)
