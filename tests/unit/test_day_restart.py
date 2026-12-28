"""After a big fall the day's own buys wait for his restart rule (RB-1014)."""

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


def _bars(on: date, first: int, step: int, many: int = 300) -> tuple[Bar, ...]:
    """Weekdays' bars up to the day before `on`, each close `step` from the last."""
    days = [d for n in range(420, 0, -1) if (d := on - timedelta(n)).weekday() < 5][-many:]
    closes = [Decimal(first + step * n) for n in range(len(days))]
    return tuple(Bar(d, c, c, c, c, 10**7) for d, c in zip(days, closes, strict=True))


def _bought(
    root: Path, on: date, fall: int = -1_600, step: int = 1, many: int = 300, **files: str
) -> tuple[int, str]:
    """The shares one buy of the day got, and its answer, by a book that fell and won back 400."""
    root.mkdir()
    free = Charges(*[Decimal(0)] * 5)
    rows = [
        day.Record(d, Decimal(p), free, Decimal(0), (), Decimal(0), 0)
        for d, p in ((HIGH, 2_000), (FELL, fall), (UP, 400))
    ]
    book._write(root / day.RECORDS, [day.HEADER, *(day._row(r) for r in rows)])
    for name, text in files.items():
        (root / f"{name}.txt").write_text(text, "utf-8")
    index = _bars(on, 1_000, step, many)
    whole = {MINE: _bars(on + timedelta(1), 50, 0), YARDSTICK: index, SPY: index}
    known = {line: tuple(b for b in bars if b.day < on) for line, bars in whole.items()}
    broker, sent = Pretend(whole, {}), list[book.Sent]()
    broker.open(on)
    wanted = [Decision("rsi2", "A", known[MINE][-1].day, Action.BUY)]
    rates = {"GBP": Decimal(1), "USD": Decimal("0.8")}
    room, due = Settings(Decimal(10_000)), {"A": MINE}
    day._orders(root, broker, room, on, None, frozenset(), wanted, due, known, rates, sent, None)
    (answer,) = sent
    return answer.filled, answer.reason or ""


def test_after_a_big_fall_the_days_buys_wait_for_the_restart_rule_and_then_go(
    tmp_path: Path,
) -> None:
    never, why = _bought(tmp_path / "never", LATER, fall=-1_400)
    assert never > 0, why
    refused = [  #: the words each refusal must say
        ("trading days", _bought(tmp_path / "soon", SOON, fall_cause=CAUSE)),
        ("not written down", _bought(tmp_path / "bare", LATER)),
        ("not written down", _bought(tmp_path / "old", LATER, fall_cause="2025-03-03 old\n")),
        ("fall_cause.txt must", _bought(tmp_path / "bad", LATER, fall_cause="bad week\n")),
        ("200-day average", _bought(tmp_path / "under", LATER, step=-1, fall_cause=CAUSE)),
        ("SPY has 199", _bought(tmp_path / "short", LATER, many=199, fall_cause=CAUSE)),
    ]
    for said, (shares, words) in refused:
        assert shares == 0 and "restart refused" in words and said in words, f"{said}: {words}"
    again, why = _bought(tmp_path / "ready", LATER, fall_cause=CAUSE)
    assert again == never, why
    assert day_parts.FALL_RELEASE == "fall_release.txt"
    lifted, why = _bought(tmp_path / "lifted", LATER, fall_release=f"{UP + timedelta(3)}\n")
    assert lifted == never, why
