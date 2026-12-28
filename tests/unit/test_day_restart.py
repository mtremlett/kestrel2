"""After a big fall the day's own buys ask his restart rule before they go (RB-1014)."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from desk import book, day, day_parts
from desk.broker import Pretend
from desk.lines import YARDSTICK, Line
from desk.orders import Charges, Settings
from desk.store import Bar
from desk.strategy import Action, Decision

HIGH, FELL, UP = date(2025, 10, 1), date(2025, 10, 2), date(2025, 10, 3)
SOON, LATER = date(2025, 10, 10), date(2025, 11, 11)
MINE, SPY = Line("A", "LSE", "GBP", 1), Line("SPY", "US", "USD", 1)
CAUSE = f"{FELL} one bad week, no fault of the desk\n"


def _bars(on: date, first: int, step: int) -> tuple[Bar, ...]:
    """300 weekdays' bars up to `on`, each close `step` from the last."""
    days = [d for n in range(420, -1, -1) if (d := on - timedelta(n)).weekday() < 5][-300:]
    closes = [Decimal(first + step * n) for n in range(len(days))]
    return tuple(Bar(d, c, c, c, c, 10**7) for d, c in zip(days, closes, strict=True))


def _bought(
    root: Path,
    on: date,
    fall: int = -1_600,
    step: int = 1,
    index: Line | None = SPY,
    aside: bool = False,
    **files: str,
) -> tuple[int, str]:
    """The shares one buy of the day got, and its answer, by a book that fell and won back 400,
    in a round handed the S&P 500 by the line `index`: New York's by SPY, London's by VUAG."""
    root.mkdir()
    free = Charges(*[Decimal(0)] * 5)
    rows = [
        day.Record(d, Decimal(p), free, Decimal(0), (), Decimal(0), 0)
        for d, p in ((HIGH, 2_000), (FELL, fall), (UP, 400))
    ]
    book._write(root / day.RECORDS, [day.HEADER, *(day_parts._row(r) for r in rows)])
    for name, text in files.items():
        (root / f"{name}.txt").write_text(text, "utf-8")
    whole = {MINE: _bars(on, 50, 0), **({index: _bars(on, 1_000, step)} if index else {})}
    known = {line: tuple(b for b in bars if b.day < on) for line, bars in whole.items()}
    market = {x.symbol: known.pop(x) for x in tuple(known) if aside and x != MINE}
    broker, sent = Pretend(whole, {}), list[book.Sent]()
    broker.open(on)
    wanted = [Decision("rsi2", "A", known[MINE][-1].day, Action.BUY)]
    rates = {"GBP": Decimal(1), "USD": Decimal("0.8")}
    room, due = Settings(Decimal(10_000)), {"A": MINE}
    day._orders(
        root, broker, room, on, None, frozenset(), wanted, due, known, rates, sent, None, market
    )
    (answer,) = sent
    return answer.filled, answer.reason or ""


def test_after_a_big_fall_a_days_buy_in_either_market_waits_for_the_restart_rule(
    tmp_path: Path,
) -> None:
    never, why = _bought(tmp_path / "never", LATER, fall=-1_400, index=None)
    assert never > 0, why
    old = "2025-03-03 an old one\n"
    for index in (SPY, YARDSTICK):
        at = tmp_path / index.symbol
        at.mkdir()
        refused = {
            "a week later": _bought(at / "soon", SOON, index=index, fall_cause=CAUSE),
            "no cause written": _bought(at / "bare", LATER, index=index),
            "an earlier fall's cause": _bought(at / "old", LATER, index=index, fall_cause=old),
            "under its average": _bought(at / "u", LATER, step=-1, index=index, fall_cause=CAUSE),
        }
        for what, (shares, words) in refused.items():
            assert shares == 0 and "restart refused" in words, f"{index.symbol}, {what}: {words}"
        again, why = _bought(at / "ready", LATER, index=index, fall_cause=CAUSE)
        assert again == never, f"{index.symbol}: {why}"
        dipped = {index.symbol: _bars(LATER, 1_000, -1)}  #: let by once, a later dip holds nothing
        assert day_parts.restart(at / "ready", dipped, LATER, Settings(Decimal(10_000))) is None
    again, why = _bought(tmp_path / "aside", LATER, aside=True, fall_cause=CAUSE)
    assert again == never, f"the index handed beside the lines: {why}"
    shares, words = _bought(tmp_path / "blind", LATER, index=None, fall_cause=CAUSE)
    assert shares == 0 and "S&P 500" in words, f"no index read: bought {shares}, {words}"
    shares, words = _bought(tmp_path / "bad", LATER, fall_cause="a bad week")
    assert shares == 0 and "fall_cause.txt" in words, f"a badly written cause: {words}"
    freed, why = _bought(tmp_path / "freed", SOON, index=None, fall_release=str(SOON))
    assert freed == never, why
