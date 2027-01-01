"""desk.day: last week's blocked signals are told once a week (RB-1146)."""

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import day, halt
from desk.broker import Pretend
from desk.lines import Line
from desk.orders import Settings
from desk.store import Bar

UK, US = Line("AAA", "LSE", "GBP", 1), Line("BBB", "US", "USD", 1)
RATES = {"GBP": Decimal(1), "USD": Decimal("0.8")}


def test_last_weeks_blocked_signals_are_told_once_a_week_whatever_rounds_run(
    tmp_path: Path,
) -> None:
    told, down = list[str](), [True]

    def tell(name: str, words: str) -> None:
        if name.startswith("blocked ") and words:
            if down:
                down.pop()
                raise OSError("not sent")
            told.append(name)

    def round_(line: Line, on: date) -> None:
        days = [on - timedelta(n) for n in range(40, -1, -1)]
        ten = Decimal(10)
        bars = tuple(Bar(d, ten, ten, ten, ten, 10**7) for d in days if d.weekday() < 5)
        broker = Pretend({line: bars}, {})
        broker.open(on)
        before = {line: tuple(b for b in bars if b.day < on)}
        day.trade(tmp_path, before, broker, Settings(Decimal(10_000)), on, RATES, tell=tell)

    for on in (date(2026, 12, 23), date(2026, 12, 30)):
        why = halt.Blocked(f"{on:%Y%m%d}-rsi2-AAA", halt.Blocker.GATE, 0, "not sent, a limit")
        halt.note(tmp_path, on, [why])
    with pytest.raises(OSError, match="not sent"):
        round_(US, date(2026, 12, 28))
    round_(US, date(2026, 12, 28))  #: London shut; the failed send left the week open
    assert told == ["blocked 2026-12-28"], "the week's first round told no list"
    round_(UK, date(2026, 12, 29))
    round_(UK, date(2026, 12, 29))
    assert told == ["blocked 2026-12-28"], "a later round of the week told it again"
    round_(UK, date(2027, 1, 4))
    round_(US, date(2027, 1, 4))
    assert told == ["blocked 2026-12-28", "blocked 2027-01-04"]
